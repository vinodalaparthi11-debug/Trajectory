"""Deterministically convert the supplied fictional filings into canonical rows.

The raw file remains byte-for-byte unchanged. A new database is built in a temporary
file and atomically replaces the prior generated database only after successful validation.
"""
from collections import defaultdict
from datetime import datetime, date
from decimal import Decimal
import json
from pathlib import Path
import sqlite3
import tempfile
from pydantic import BaseModel, ConfigDict, field_validator
from ingest import Snapshot, inr, ROOT

# No CIN was provided. ZZ deliberately does not represent an actual state code.
DEMO_CIN = 'U00000ZZ2016PTC999999'

class RawFile(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    note: str
    company: str
    filings: list[dict]

    @field_validator('filings')
    @classmethod
    def validate_records(cls, rows):
        for r in rows:
            if not all(isinstance(r.get(k),str) and r[k].strip() for k in ('id','form','filed')):
                raise ValueError('Each filing needs a source ID, form and filing date')
            normalize_date(r['filed'])
            if 'financial_year' not in r:
                raise ValueError('Financial year field is required (may be null)')
            if r['form'] in ('Accounts','Annual return') and not isinstance(r['financial_year'],str):
                raise ValueError('Accounts and returns need a financial year')
        return rows

def normalize_date(value):
    for fmt in ('%Y-%m-%d','%d/%m/%Y'):
        try:
            return datetime.strptime(value,fmt).date().isoformat()
        except ValueError:
            pass
    raise ValueError(f'Invalid filing date: {value}')

def evidence(r):
    return json.dumps(r, ensure_ascii=False, indent=2)

def amount(n):
    return '₹'+format(n/100000,',.2f').rstrip('0').rstrip('.')+' lakh'

def build_snapshot(path):
    # JSON numbers are retained as supplied for original evidence; normalized money is Decimal-based.
    raw=RawFile.model_validate_json(path.read_text(encoding='utf-8'))
    if raw.company!='Tarangini Packaging Private Limited':
        raise ValueError('This adapter is scoped to the assigned Tarangini fictional file.')
    issues=[]
    def issue(kind,handling,ids=(),fy=None):
        issues.append(dict(type=kind,handling=handling,source_ids=list(ids),fiscal_year=fy))
    issue('IDENTITY_MISSING','The supplied file has no CIN or current company status. The app uses a deliberately non-registry demo key (ZZ state placeholder) and leaves status unknown.')
    canonical={}
    raw_rows=[]
    for index,r in enumerate(raw.filings,1):
        normalized=normalize_date(r['filed'])
        raw_rows.append((index,r['id'],normalized,evidence(r)))
        clean={**r,'filed':normalized}
        if r['filed']!=normalized:
            issue('DATE_NORMALIZED',f"{r['id']}: '{r['filed']}' was parsed as {normalized} using DD/MM/YYYY; the original is retained.",[r['id']],r['financial_year'])
        if r['id'] in canonical:
            if canonical[r['id']]!=clean:
                raise ValueError(f"Conflicting records share ID {r['id']}; manual review required")
            issue('DUPLICATE_FILING',f"{r['id']} occurs twice with identical values after date normalization. Counted once; both originals remain available.",[r['id']],r['financial_year'])
        else:
            canonical[r['id']]=clean
    records=list(canonical.values())
    accounts=defaultdict(list)
    for r in records:
        if r['form']=='Accounts':
            accounts[r['financial_year']].append(r)
    issue('UNIT_NORMALIZATION','Accounts use rupees, lakhs and crores. Converted the declared units to whole INR using ×1, ×100,000 and ×10,000,000 respectively. Original units remain visible.',[r['id'] for r in records if r['form']=='Accounts'])
    selected={}
    caveats={}
    for fy,rows in accounts.items():
        rows.sort(key=lambda r:r['filed'])
        if len(rows)>1:
            revised=[r for r in rows if str(r.get('note','')).casefold()=='revised']
            if len(revised)!=1 or revised[0]!=rows[-1]:
                raise ValueError(f"Conflicting accounts for {fy}: no unambiguous latest revised filing")
            chosen=revised[0]
            caveats[fy]=f"Explicit revised filing {chosen['id']} supersedes {rows[0]['id']} for the same FY. Both are retained."
            old=rows[0]
            issue('REVISED_ACCOUNTS',caveats[fy]+f" Revenue changed from {old['revenue']} to {chosen['revenue']} lakh; profit from {old['profit']} to {chosen['profit']} lakh.",[r['id'] for r in rows],fy)
        else:
            chosen=rows[0]
        selected[fy]=chosen
    # Detect extreme consecutive-year drops/rebounds; do not guess a replacement unit.
    flagged=set()
    years=sorted(selected)
    for i,fy in enumerate(years[1:-1],1):
        a,b,c=(selected[y] for y in years[i-1:i+2])
        if int(fy[:4])-int(years[i-1][:4])!=1 or int(years[i+1][:4])-int(fy[:4])!=1:
            continue
        prev,cur,nxt=[inr(Decimal(str(r['revenue'])),r['unit']) for r in (a,b,c)]
        if prev and cur is not None and cur < prev*.1 and nxt > cur*10:
            flagged.add(fy)
            caveats[fy]=(f"Source states {b['revenue']} {b['unit']} revenue and {b['profit']} {b['unit']} profit. "
                          "An extreme drop followed by rebound suggests a possible unit or reporting anomaly. "
                          "Kept as filed; no correction inferred. Excluded from adjacent YoY comparisons.")
            issue('SUSPICIOUS_UNIT',caveats[fy],[a['id'],b['id'],c['id']],fy)
    financials=[]
    for y in range(min(int(f[:4]) for f in selected), max(int(f[:4]) for f in selected)+1):
        fy=f'{y}-{(y+1)%100:02d}'
        if fy not in selected:
            financials.append(dict(fiscal_year=fy,unit='rupees',revenue=None,profit=None,confidence_badge='MISSING',footnote_caveat='No Accounts filing provided.'))
            continue
        r=selected[fy]
        financials.append(dict(fiscal_year=fy,unit=r['unit'],revenue=r['revenue'],profit=r['profit'],
                               confidence_badge='FLAGGED' if fy in flagged else 'FILING_REPORTED',
                               footnote_caveat=caveats.get(fy),source_id=r['id'],source_quote=evidence(r),filed_on=r['filed']))
    loan_reg=[r for r in records if r['form']=='Loan registered']
    loan_repaid=[r for r in records if r['form']=='Loan repaid']
    for repayment in loan_repaid:
        for registration in loan_reg:
            if repayment['lender']==registration['lender'] and repayment['amount_inr']==registration['amount_inr'] and repayment['filed']<registration['filed']:
                issue('LOAN_CHRONOLOGY',f"Repayment {repayment['id']} ({repayment['filed']}) precedes a matching lender/amount registration {registration['id']} ({registration['filed']}). Kept both in filing-date order; cannot confirm they concern the same loan or infer an outstanding balance.",[repayment['id'],registration['id']])
    timeline=[]
    def add(r,category,title,summary):
        timeline.append(dict(event_date=r['filed'],category=category,title=title,summary=summary,source_id=r['id'],source_quote=evidence(r)))
    for r in sorted(records,key=lambda r:r['filed']):
        form=r['form']
        if form=='Incorporation':
            add(r,'INCORPORATION','Company incorporated',f"Directors: {', '.join(r['directors'])}. Initial capital: {amount(r['capital_inr'])}.")
        elif form=='Accounts':
            fy=r['financial_year']
            label='Revised accounts filed' if r.get('note')=='Revised' else 'Accounts filed'
            chosen=selected[fy]['id']==r['id']
            status='Used in financial chart.' if chosen else 'Superseded by the explicitly revised filing; not counted twice.'
            add(r,'ACCOUNTS',f"{label} · {fy}",f"Revenue {amount(inr(Decimal(str(r['revenue'])),r['unit']))}; profit {amount(inr(Decimal(str(r['profit'])),r['unit']))}. {status}")
        elif form=='Annual return':
            add(r,'ANNUAL_RETURN',f"Annual return · {r['financial_year']}",f"{r['shareholders']} shareholders reported.")
        elif form=='Share allotment':
            add(r,'SHARE_ALLOTMENT','Shares allotted',f"{r['shares']:,} shares; {amount(r['raised_inr'])} raised.")
        elif form=='Loan registered':
            add(r,'LOAN_REGISTERED','Loan registration recorded',f"{amount(r['amount_inr'])} from {r['lender']}. See loan chronology warning.")
        elif form=='Loan repaid':
            add(r,'LOAN_REPAID','Loan repayment recorded',f"{amount(r['amount_inr'])} to {r['lender']}. Chronology is inconsistent; linkage is unconfirmed.")
        elif form in ('Director left','Director joined'):
            add(r,'DIRECTOR_CHANGE',f"{r['name']} {'left' if form=='Director left' else 'joined'} as director",f"{form} filing received.")
        else:
            add(r,'OTHER',form,'Filing recorded; inspect source for details.')
    snap=Snapshot.model_validate(dict(company=dict(cin=DEMO_CIN,legal_name=raw.company,brand_name='Tarangini Packaging',domain=None,current_status='UNKNOWN',is_fictional=True),financials=financials,timeline_events=timeline))
    return snap,raw_rows,issues

def rebuild_assigned(path,db_path):
    snap, raw_rows, issues=build_snapshot(path)
    db_path=Path(db_path).resolve()
    # Build a fresh database; never modify the attached source.
    with tempfile.TemporaryDirectory(dir=db_path.parent) as tmp:
        staged=Path(tmp)/'company.db'
        conn=sqlite3.connect(staged)
        try:
            conn.executescript((ROOT/'schema.sql').read_text())
            with conn:
                c=snap.company
                conn.execute("INSERT INTO companies(cin,legal_name,brand_name,domain,current_status,is_fictional,is_primary,cin_is_placeholder) VALUES (?,?,?,?,?,1,1,1)",(c.cin,c.legal_name,c.brand_name,c.domain,c.current_status))
                conn.executemany("INSERT INTO financials(cin,fiscal_year,revenue_inr,profit_inr,confidence_badge,footnote_caveat,source_id,source_quote,filed_on) VALUES (?,?,?,?,?,?,?,?,?)",[(c.cin,f.fiscal_year,inr(f.revenue,f.unit),inr(f.profit,f.unit),f.confidence_badge,f.footnote_caveat,f.source_id,f.source_quote,f.filed_on) for f in snap.financials])
                conn.executemany("INSERT INTO timeline_events(cin,event_date,category,title,summary,source_id,source_quote) VALUES (?,?,?,?,?,?,?)",[(c.cin,e.event_date,e.category,e.title,e.summary,e.source_id,e.source_quote) for e in snap.timeline_events])
                conn.executemany("INSERT INTO raw_filings(cin,input_index,source_id,normalized_date,raw_json) VALUES (?,?,?,?,?)",[(c.cin,*r) for r in raw_rows])
                conn.executemany("INSERT INTO quality_issues(cin,fiscal_year,type,handling,source_ids_json) VALUES (?,?,?,?,?)",[(c.cin,i['fiscal_year'],i['type'],i['handling'],json.dumps(i['source_ids'])) for i in issues])
            assert conn.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        finally:
            conn.close()
        staged.replace(db_path)
    return 1
