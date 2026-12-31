"""Read-only API for the Trajectory fictional company demo."""
from contextlib import contextmanager
import os
import re
import sqlite3
from pathlib import Path
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from ingest import DB_PATH, CIN_PATTERN

app = FastAPI(title='Trajectory API', description='Fictional Indian company intelligence. Even MCA_VERIFIED badges are simulated.')
app.add_middleware(CORSMiddleware, allow_origins=os.getenv('ALLOWED_ORIGINS','http://localhost:5173,http://127.0.0.1:5173').split(','),
                   allow_methods=['GET'], allow_headers=['*'])

@contextmanager
def database():
    path = Path(os.getenv('TRAJECTORY_DB',str(DB_PATH))).resolve()
    if not path.is_file():
        raise HTTPException(503, 'Database not initialized. Run python ingest.py first.')
    conn = sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()

@app.get('/api/companies')
def companies(q: str = Query('', max_length=100)):
    # instr avoids accidentally interpreting % and _ as SQL wildcards.
    with database() as conn:
        rows = conn.execute('''SELECT * FROM companies WHERE instr(lower(legal_name),lower(?))>0
            OR instr(lower(brand_name),lower(?))>0 OR instr(lower(cin),lower(?))>0 ORDER BY legal_name''', (q.strip(),)*3)
        results = [dict(r) for r in rows]
    for company in results:
        company['is_fictional'] = bool(company['is_fictional'])
    return {'companies':results}


def expand_years(rows):
    """Add explicit null rows for unrecorded interior FYs without inventing evidence."""
    if not rows:
        return []
    by_year = {int(r['fiscal_year'][:4]): dict(r) for r in rows}
    result = []
    for y in range(min(by_year),max(by_year)+1):
        fy = f'{y}-{(y+1)%100:02d}'
        row = by_year.get(y, dict(id=None, fiscal_year=fy, revenue_inr=None, profit_inr=None,
                    confidence_badge='MISSING', footnote_caveat='No financial record provided for this year.',
                    source_id=None, source_quote=None, filed_on=None))
        row['fy_label'] = f'FY{(y+1)%100:02d}'
        for name in ('revenue','profit'):
            amount = row[f'{name}_inr']
            row[f'{name}_inr_cr'] = amount/10_000_000 if amount is not None else None
        rev, profit = row['revenue_inr'],row['profit_inr']
        row['profit_margin_pct'] = round(profit/rev*100,2) if rev and profit is not None else None
        previous = result[-1] if result else None
        # Avoid comparing estimates or jumping across gaps. Only simulated MCA records qualify here.
        row['revenue_yoy_pct'] = None
        if previous and previous['confidence_badge']==row['confidence_badge']=='MCA_VERIFIED' and previous['revenue_inr'] and rev is not None:
            row['revenue_yoy_pct'] = round((rev-previous['revenue_inr'])/previous['revenue_inr']*100,2)
        result.append(row)
    return result

@app.get('/api/company/{cin}')
def company_detail(cin: str):
    cin = cin.strip().upper()
    if not re.fullmatch(CIN_PATTERN, cin):
        raise HTTPException(422,'Invalid CIN format: expected a 21-character Indian CIN')
    with database() as conn:
        company = conn.execute('SELECT * FROM companies WHERE cin=?',(cin,)).fetchone()
        if company is None:
            raise HTTPException(404,'Company not found')
        financials = expand_years(list(conn.execute('SELECT * FROM financials WHERE cin=? ORDER BY fiscal_year',(cin,))))
        timeline = [dict(r) for r in conn.execute('SELECT * FROM timeline_events WHERE cin=? ORDER BY event_date,id',(cin,))]
    identity = dict(company)
    identity['is_fictional'] = bool(identity['is_fictional'])
    issues = []
    for f in financials:
        fy, badge = f['fiscal_year'],f['confidence_badge']
        if badge == 'MISSING':
            issues.append({'fiscal_year':fy,'type':'REVENUE_GAP','handling':'Keep null and break the chart line; no zero fill or invented citation.'})
        elif badge == 'ESTIMATED':
            issues.append({'fiscal_year':fy,'type':'ESTIMATED_REVENUE','handling':'Display as estimated, with caveat; exclude from verified YoY calculations.'})
        elif badge == 'REPORTED_NEWS':
            issues.append({'fiscal_year':fy,'type':'REPORTED_REVENUE','handling':'Display as reported but not verified; exclude from verified YoY calculations.'})
        if f['footnote_caveat'] and badge != 'MISSING':
            issues.append({'fiscal_year':fy,'type':'FOOTNOTE','handling':f['footnote_caveat']})
        if f['profit_inr'] is None and badge != 'MISSING':
            issues.append({'fiscal_year':fy,'type':'PROFIT_NOT_DISCLOSED','handling':'Keep profit and margin null.'})
    return {'company':identity,'data_disclaimer':'All company identities, CINs, evidence and MCA_VERIFIED labels are simulated; not real MCA records.',
            'financials':financials,'timeline_events':timeline,
            'revenue_gaps':[f['fiscal_year'] for f in financials if f['revenue_inr'] is None],
            'failure_tracks':[e for e in timeline if e['category']=='FAILED_PRODUCT'],
            'data_issues':issues}
