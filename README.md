# CodeTrack — Competitive Programming Progress Tracker

Centralized full-stack platform to monitor, compare, and analyze competitive programming progress across **AtCoder** and **Codeforces**.

## Tech Stack
- **Frontend:** React 18, Vite, Tailwind CSS, Lucide React, Recharts
- **Backend:** Python 3.12+, FastAPI, SQLAlchemy, Pydantic, HTTPX, Pandas, OpenPyXL
- **Database:** SQLite (local development) / PostgreSQL-compatible via `DATABASE_URL`

## Windows 11 PowerShell Setup (`D:\CodeTrack`)

### 1. Backend
```powershell
cd D:\CodeTrack\codetrack\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### 2. Frontend
```powershell
cd D:\CodeTrack\codetrack\frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser.
