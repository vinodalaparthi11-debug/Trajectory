# Trajectory — Tarangini Packaging

A responsive, structured-first dashboard for the supplied fictional company.
It tells the financial and filing history, explains known data problems, and exposes original source evidence for the reader to verify.

**Nothing here is actual MCA verification.** The supplied file contains no CIN, domain or current company status. Trajectory uses the clearly labeled local **demo ID U00000ZZ2016PTC999999** (ZZ is intentionally not a registry state code); status is unknown. The three startup samples from early development remain in backend/data for regression tests, but the public site only showcases the assigned Tarangini dataset.

## Quick preview (without npm install)

Extract the ZIP and open PowerShell in the Trajectory folder:

    python -m http.server 8080 --directory frontend/dist

Open http://localhost:8080. The ZIP contains the prebuilt website. Serve via HTTP; do not double-click index.html.

## Run locally using the actual stack

Install Python 3.11+ and Node.js 22+. Open two VS Code terminals.

### Terminal 1: backend

    cd backend
    python -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install -r requirements.txt
    python ingest.py
    python -m unittest -v
    python -m uvicorn main:app --reload

If PowerShell prevents activation, use .\.venv\Scripts\python.exe instead of python in the relevant commands.
On macOS/Linux use source .venv/bin/activate.
Swagger: http://127.0.0.1:8000/docs

Endpoints:
- GET /api/companies?q=tarangini
- GET /api/company/U00000ZZ2016PTC999999

### Terminal 2: React

    cd frontend
    npm ci
    npm run dev

Open http://localhost:5173. Vite proxies API calls to the local FastAPI server. Keep both terminals open.

## How data flows

    backend/raw/filings.json (exact original)
        -> import_filings.py (normalize, deduplicate, select revisions, flag)
        -> Pydantic Snapshot validation
        -> SQLite company_intel.db
        -> read-only FastAPI
        -> React dashboard + evidence drawer

The three relational tables companies, financials and timeline_events store canonical data. Two additional tables, raw_filings and quality_issues, preserve every input row and the audit trail. No AI alters numbers. The one-minute overview is a template based on deterministic facts; no live LLM agents are used.

Default ingestion rebuilds the generated database atomically from the original assigned file. It retains all 19 source rows and 18 unique filing IDs. Duplicate IDs are accepted only after date normalization proves equality; conflicting duplicates without a resolution rule are rejected. Explicit latest revised accounts supersede prior accounts. The data source is never edited.

| Problem | Handling |
|---|---|
| CIN/status not provided | Local placeholder and unknown status |
| Rupees, lakhs, crores | Normalize to exact whole rupees; retain source unit |
| S1081 duplicate with mixed dates | Parse DD/MM/YYYY and ISO; keep one canonical record, two raw copies |
| FY2020-21 absent | Null revenue/profit, break chart, no fabricated evidence |
| FY2021-22 revised S1171 | Use explicit revision; retain both S1166 and S1171 |
| FY2023-24 suspicious value | Keep 8.91 lakhs revenue and 0.77 lakhs profit as explicitly filed, flag possible error; do not infer crores; suppress adjacent YoY |
| Loan repayment earlier than registration | Preserve both in date order, flag inconsistency, do not infer loan balance or linkage |
| Dates across accounting periods | Financial years and filing dates are kept separately |

All financial values and quotes are fictional. Source drawer shows the original JSON records by source ID. Accounts on a later filing date retain their own financial year. No failed product or pivot is invented; none is present in the assigned data.

## Publish on GitHub Pages

The local app runs FastAPI + SQLite. GitHub Pages is static hosting, so the included GitHub Actions workflow builds validated JSON snapshots using the same API logic, then publishes the React production build. Every public value is derived from SQLite; no backend keys or sign-in are needed.

1. Create an empty **public** GitHub repository, e.g. trajectory.
2. In the extracted project root:

       git init
       git add .
       git commit -m "Build Trajectory filing intelligence dashboard"
       git branch -M main
       git remote add origin https://github.com/YOUR_USERNAME/trajectory.git
       git push -u origin main

3. Open Settings > Pages and choose GitHub Actions as Source.
4. Open Actions > Deploy Trajectory to GitHub Pages and run the workflow if needed.
5. Use the deployment URL from the successful workflow. Usually https://YOUR_USERNAME.github.io/trajectory/. Open it in an incognito window without signing in to verify access.

The .github/workflows/pages.yml file regenerates the canonical database and static JSON on each push, tests the backend, builds React and deploys. The frontend/dist folder is supplied in the ZIP for fast preview but is ignored by Git; the workflow builds it anew. See SUBMISSION_GUIDE.md for chats and video.

## Updating the supplied source

Keep backend/raw/filings.json as the source. When editing code or rebuilding:

    python backend/ingest.py
    python backend/export_static.py
    cd frontend
    npm run build

The adapter intentionally targets this assignment's schema and company, not arbitrary real-world filings. To include optional generated startup fixtures, use a separate database with e.g. python ingest.py data/neelrekha.json --db examples.db (from backend). They are not part of the submission site.
