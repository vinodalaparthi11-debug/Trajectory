"""Validate fictional company snapshots and import them atomically into SQLite."""
import argparse
import json
import re
import sqlite3
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Literal, Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints, field_validator, model_validator, ValidationError

ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / 'company_intel.db'
CIN_PATTERN = r'^[LU][0-9]{5}[A-Z]{2}[0-9]{4}[A-Z]{3}[0-9]{6}$'
NonEmpty = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
CIN = Annotated[str, StringConstraints(pattern=CIN_PATTERN)]
Badge = Literal['MCA_VERIFIED', 'REPORTED_NEWS', 'ESTIMATED', 'MISSING', 'FILING_REPORTED', 'FLAGGED']
Unit = Literal['rupees', 'lakhs', 'crores']
CATEGORY = Literal['INCORPORATION','LAUNCH','FAILED_PRODUCT','PIVOT','LAYOFFS','DIRECTOR_CHANGE','FUNDING','ACQUISITION','OTHER','ACCOUNTS','ANNUAL_RETURN','LOAN_REGISTERED','LOAN_REPAID','SHARE_ALLOTMENT']
MULTIPLIER = {'rupees': 1, 'lakhs': 100_000, 'crores': 10_000_000}

class StrictRecord(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)

class Company(StrictRecord):
    cin: CIN
    legal_name: NonEmpty
    brand_name: NonEmpty
    domain: NonEmpty | None = None
    current_status: Literal['ACTIVE','ACQUIRED','STRUCK_OFF','DORMANT','UNKNOWN']
    is_fictional: Literal[True]

    @field_validator('is_fictional', mode='before')
    @classmethod
    def fictional_only(cls, value):
        if value is not True:
            raise ValueError('This demo accepts only explicitly fictional data')
        return value

    @field_validator('cin')
    @classmethod
    def validate_year(cls, value):
        if not 1850 <= int(value[8:12]) <= date.today().year:
            raise ValueError('CIN contains an implausible incorporation year')
        return value


def iso_date(value):
    if not isinstance(value, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
        raise ValueError('Date must be YYYY-MM-DD')
    date.fromisoformat(value)  # rejects impossible dates
    return value


def inr(value: Decimal | None, unit: str) -> int | None:
    if value is None:
        return None
    result = value * MULTIPLIER[unit]
    if not result.is_finite() or result != result.to_integral_value() or abs(result) > 2**63 - 1:
        raise ValueError('Amount must normalize to whole rupees within SQLite integer range')
    return int(result)

class Financial(StrictRecord):
    fiscal_year: str
    unit: Unit
    revenue: Decimal | None
    profit: Decimal | None
    confidence_badge: Badge
    footnote_caveat: NonEmpty | None = None
    source_id: NonEmpty | None = None
    source_quote: NonEmpty | None = None
    filed_on: str | None = None

    @field_validator('revenue', 'profit', mode='before')
    @classmethod
    def parse_number(cls, value):
        if value is None:
            return None
        if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
            raise ValueError('Money must be a JSON number or null')
        amount = Decimal(str(value))
        if not amount.is_finite():
            raise ValueError('Money must be finite')
        return amount

    @field_validator('fiscal_year')
    @classmethod
    def fiscal_year_format(cls, value):
        if not re.fullmatch(r'\d{4}-\d{2}', value) or int(value[-2:]) != (int(value[:4])+1)%100:
            raise ValueError('Use consecutive Indian financial years, e.g. 2020-21')
        if not 1850 <= int(value[:4]) <= 9998:
            raise ValueError('Invalid FY start year')
        return value

    @field_validator('filed_on')
    @classmethod
    def valid_date(cls, value):
        return iso_date(value) if value is not None else None

    @model_validator(mode='after')
    def consistency(self):
        rev = inr(self.revenue, self.unit)
        inr(self.profit, self.unit)
        if rev is not None and rev < 0:
            raise ValueError('Revenue cannot be negative; profit may be negative')
        proof = (self.source_id, self.source_quote, self.filed_on)
        if self.confidence_badge == 'MISSING':
            if rev is not None or self.profit is not None or any(x is not None for x in proof):
                raise ValueError('Missing rows cannot contain numbers or invented filing evidence')
        else:
            if rev is None or not all(proof):
                raise ValueError('Non-missing rows require revenue and source evidence')
            if date.fromisoformat(self.filed_on) < date(int(self.fiscal_year[:4])+1, 3, 31):
                raise ValueError('Full-year evidence cannot predate the FY end')
        if self.confidence_badge == 'ESTIMATED' and not self.footnote_caveat:
            raise ValueError('Estimates require a caveat')
        return self

class TimelineEvent(StrictRecord):
    event_date: str
    category: CATEGORY
    title: NonEmpty
    summary: NonEmpty
    source_id: NonEmpty
    source_quote: NonEmpty

    @field_validator('event_date')
    @classmethod
    def valid_date(cls, value):
        return iso_date(value)

class Snapshot(StrictRecord):
    company: Company
    financials: list[Financial]
    timeline_events: list[TimelineEvent]

    @model_validator(mode='after')
    def unique_records(self):
        years = [f.fiscal_year for f in self.financials]
        if len(years) != len(set(years)):
            raise ValueError('Duplicate fiscal years: resolve competing filings explicitly before import')
        event_keys = [(e.event_date, e.category, e.title) for e in self.timeline_events]
        if len(event_keys) != len(set(event_keys)):
            raise ValueError('Duplicate timeline events')
        incorporation_year = int(self.company.cin[8:12])
        if any(int(f.fiscal_year[:4])+1 < incorporation_year for f in self.financials):
            raise ValueError('A financial year predates company incorporation year')
        if any(int(e.event_date[:4]) < incorporation_year for e in self.timeline_events):
            raise ValueError('An event predates the CIN incorporation year')
        return self


def load_snapshot(path: Path) -> Snapshot:
    # Decimal parsing preserves decimal input exactly before unit conversion.
    return Snapshot.model_validate(json.loads(path.read_text(encoding='utf-8'), parse_float=Decimal))


def ingest(paths: list[Path], db_path: Path = DB_PATH):
    snapshots = [load_snapshot(p) for p in paths]  # validate everything BEFORE writing
    cins = [s.company.cin for s in snapshots]
    if len(cins) != len(set(cins)):
        raise ValueError('Duplicate CIN snapshots in the same import')
    conn = sqlite3.connect(db_path)
    try:
        conn.execute('PRAGMA foreign_keys = ON')
        conn.executescript((ROOT / 'schema.sql').read_text())
        with conn:  # commit all snapshots or roll them all back
            for s in snapshots:
                c = s.company
                conn.execute('''INSERT INTO companies(cin, legal_name, brand_name, domain, current_status, is_fictional)
                    VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(cin) DO UPDATE SET
                    legal_name=excluded.legal_name, brand_name=excluded.brand_name, domain=excluded.domain,
                    current_status=excluded.current_status, is_fictional=excluded.is_fictional''',
                    (c.cin,c.legal_name,c.brand_name,c.domain,c.current_status,int(c.is_fictional)))
                # Replace this company's snapshot only, making repeat imports idempotent.
                conn.execute('DELETE FROM financials WHERE cin=?', (c.cin,))
                conn.execute('DELETE FROM timeline_events WHERE cin=?', (c.cin,))
                conn.executemany('''INSERT INTO financials(cin,fiscal_year,revenue_inr,profit_inr,confidence_badge,
                    footnote_caveat,source_id,source_quote,filed_on) VALUES (?,?,?,?,?,?,?,?,?)''', [
                    (c.cin,f.fiscal_year,inr(f.revenue,f.unit),inr(f.profit,f.unit),f.confidence_badge,
                     f.footnote_caveat,f.source_id,f.source_quote,f.filed_on) for f in s.financials])
                conn.executemany('''INSERT INTO timeline_events(cin,event_date,category,title,summary,source_id,source_quote)
                    VALUES (?,?,?,?,?,?,?)''', [(c.cin,e.event_date,e.category,e.title,e.summary,e.source_id,e.source_quote)
                    for e in s.timeline_events])
    finally:
        conn.close()
    return len(snapshots)

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('files', nargs='*', type=Path)
    parser.add_argument('--db', type=Path, default=DB_PATH)
    args = parser.parse_args()
    try:
        if args.files:
            count = ingest(args.files, args.db)
        else:
            from import_filings import rebuild_assigned
            count = rebuild_assigned(ROOT/'raw'/'filings.json', args.db)
        print(f'Imported {count} fictional company snapshot(s) into {args.db}')
    except (ValidationError, ValueError, OSError, sqlite3.Error) as exc:
        parser.exit(1, f'Import rejected: {exc}\n')
