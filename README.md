# Trajectory

A responsive company intelligence dashboard for fictional Indian companies.
It separates structured financial data from narratives, preserves source evidence, and explains data gaps and caveats.

**Demo disclaimer:** All three sample companies, CINs, financial figures and quotes are fictional. MCA_VERIFIED is a simulated confidence label, not an actual MCA lookup or audit. The full assigned Tarangini Packaging dataset was not provided; replace or adapt the sample data when you receive it.

## What is included

- Python 3.11+ / Pydantic ingestion and SQLite schema with three relational tables.
- FastAPI endpoints for company search and details, including data-quality issues, margins, gaps and failure tracks.
- React frontend with company selection/search, responsive chart for revenue and profit, data quality report, timeline category filters and click-to-verify source drawer.
- GitHub Actions workflow that regenerates public data from SQLite and deploys React to GitHub Pages without authentication or a separate API server.
- A prebuilt static frontend for quick local preview.
- No AI agents yet: the five requested tasks form the deterministic foundation. The overview is generated from structured fields without an LLM.

## 1. Quick preview (Windows, no npm install needed)

Extract the ZIP, open PowerShell in the extracted Trajectory directory and run:

    python -m http.server 8080 --directory frontend/dist

Open http://localhost:8080 in a browser. This previews the generated static snapshot included in the ZIP. Do not double-click index.html; the browser needs HTTP to fetch JSON.

## 2. Run the full application locally (React + FastAPI + SQLite)

Install Python 3.11 or newer and Node.js 22 or newer. Use VS Code and two terminals.

### Terminal 1 — backend

From the project root:

    cd backend
    python -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install -r requirements.txt
    python ingest.py
    python -m uvicorn main:app --reload

If PowerShell blocks activation, invoke the virtual environment's Python directly instead:

    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    .\.venv\Scripts\python.exe ingest.py
    .\.venv\Scripts\python.exe -m uvicorn main:app --reload

On macOS/Linux replace activation with `source .venv/bin/activate`.

Open http://127.0.0.1:8000/docs to test the API:

- GET /api/companies (optional q=neel)
- GET /api/company/U62010TG2019PTC900001

### Terminal 2 — frontend

From the project root:

    cd frontend
    npm ci
    npm run dev

Open the Vite address, usually http://localhost:5173.
Vite proxies /api requests to http://127.0.0.1:8000. Keep both terminals running.

## 3. Explore and test the features

- Choose Neelrekha and verify FY22 has a gap, not zero.
- FY24 displays a footnote; FY25 is estimated and uses an outlined marker with dashed line from FY24.
- Click a chart point, Inspect button, source link or data quality record to open the citation drawer.
- Toggle profit/revenue with the chart controls.
- Filter timeline to Failed product to view DeskFlow discontinued.
- Search for U62010TG2019PTC900099 to trigger an unknown-CIN error.
- Open browser developer tools and switch to a 390px phone viewport.

Run backend regression tests from the backend directory:

    python -m unittest -v

## 4. Publish through GitHub Pages (no sign-in for viewers)

GitHub Pages cannot execute Python or store a live SQLite database. This project's GitHub workflow therefore creates JSON snapshots from the real local API logic during a build, then serves the snapshots to React.

1. Sign in to your own GitHub account and create a new **public** repository called trajectory. Do not initialize it with a README if using the commands below.
2. In the extracted Trajectory project root, open a terminal and run:

    git init
    git add .
    git commit -m "Build Trajectory company intelligence dashboard"
    git branch -M main
    git remote add origin https://github.com/YOUR_USERNAME/trajectory.git
    git push -u origin main

Replace YOUR_USERNAME with your actual GitHub username. Authenticate to GitHub if prompted. If Git requires your name/email, set your preferred Git identity with git config user.name and git config user.email.
3. In the repository Settings > Pages, choose GitHub Actions as the deployment source.
4. Open Actions, select Deploy Trajectory to GitHub Pages, and use Run workflow if it did not run successfully after the push.
5. When it succeeds, copy the deployed URL shown by the Pages deployment. Usually it is https://YOUR_USERNAME.github.io/trajectory/. Share that public URL with your reviewer. No sign-in should be needed to view it.

The repository includes .github/workflows/pages.yml. Do not remove that hidden folder. It automatically validates/imports data, runs tests, exports snapshot files, builds React and deploys.

## 5. Regenerate data and update

Edit JSON files in backend/data (preserve the schema), then from the root:

    python backend/ingest.py
    python backend/export_static.py
    cd frontend
    npm run build

For a public deployment, commit/push source changes; GitHub Actions regenerates snapshots automatically. Data under frontend/public/data comes from the backend, not an LLM or separately written chart numbers.

If you want a live API in production later, deploy FastAPI to a Python hosting service and set VITE_API_URL at frontend build time to its HTTPS base URL. Set ALLOWED_ORIGINS on the backend to your frontend origin. Do not expose secret keys in VITE_ variables.

## Data handling decisions

- Indian FY strings use YYYY-YY; filing dates and event dates use YYYY-MM-DD.
- Exact integer rupees are stored; crore display values are calculated deterministically.
- Null is not zero; no interpolated data across gaps.
- Estimates are labeled and excluded from verified YoY comparisons.
- Negative profit is valid; absent profit stays null.
- Inconsistent units, dates, duplicate years and malformed CIN syntax are rejected.
- Existing company snapshots are replaced atomically on re-import. Real amended filings need a raw-filings table and explicit canonicalization/source retention; that is outside these demo snapshots.
- Source quotes and identifiers come from the provided synthetic fixture rows; no claims of actual verification.

## Folder structure

    Trajectory/
      backend/              SQLite, ingestion, FastAPI, sample JSON, tests
      frontend/             React source, Vite, exported JSON, prebuilt static app
      .github/workflows/    automatic GitHub Pages deployment
      README.md             setup and publication instructions
