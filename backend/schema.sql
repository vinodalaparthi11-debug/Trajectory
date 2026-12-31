PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS companies (
    cin TEXT PRIMARY KEY NOT NULL CHECK(length(cin) = 21),
    legal_name TEXT NOT NULL,
    brand_name TEXT NOT NULL,
    domain TEXT,
    current_status TEXT NOT NULL CHECK(current_status IN ('ACTIVE','ACQUIRED','STRUCK_OFF','DORMANT')),
    is_fictional INTEGER NOT NULL CHECK(is_fictional = 1)
) STRICT;

CREATE TABLE IF NOT EXISTS financials (
    id INTEGER PRIMARY KEY,
    cin TEXT NOT NULL REFERENCES companies(cin) ON DELETE CASCADE,
    fiscal_year TEXT NOT NULL CHECK(length(fiscal_year) = 7),
    revenue_inr INTEGER CHECK(revenue_inr >= 0),
    profit_inr INTEGER,
    confidence_badge TEXT NOT NULL CHECK(confidence_badge IN ('MCA_VERIFIED','REPORTED_NEWS','ESTIMATED','MISSING')),
    footnote_caveat TEXT,
    source_id TEXT,
    source_quote TEXT,
    filed_on TEXT,
    UNIQUE(cin, fiscal_year),
    CHECK ((confidence_badge = 'MISSING' AND revenue_inr IS NULL AND profit_inr IS NULL AND source_id IS NULL AND source_quote IS NULL AND filed_on IS NULL)
        OR (confidence_badge <> 'MISSING' AND revenue_inr IS NOT NULL AND source_id IS NOT NULL AND source_quote IS NOT NULL AND filed_on IS NOT NULL)),
    CHECK (confidence_badge <> 'ESTIMATED' OR (footnote_caveat IS NOT NULL AND length(trim(footnote_caveat)) > 0))
) STRICT;

CREATE TABLE IF NOT EXISTS timeline_events (
    id INTEGER PRIMARY KEY,
    cin TEXT NOT NULL REFERENCES companies(cin) ON DELETE CASCADE,
    event_date TEXT NOT NULL CHECK(length(event_date) = 10),
    category TEXT NOT NULL CHECK(category IN ('INCORPORATION','LAUNCH','FAILED_PRODUCT','PIVOT','LAYOFFS','DIRECTOR_CHANGE','FUNDING','ACQUISITION','OTHER')),
    title TEXT NOT NULL,
    summary TEXT NOT NULL,
    source_id TEXT NOT NULL,
    source_quote TEXT NOT NULL,
    UNIQUE(cin, event_date, category, title)
) STRICT;

CREATE INDEX IF NOT EXISTS idx_timeline_company_date ON timeline_events(cin, event_date);
