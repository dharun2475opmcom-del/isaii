# WorkBalance – AI-Powered Workforce Optimization Agent

React + Vite + Tailwind • FastAPI • Gemini API • in-memory sample data

## Architecture
One central `WorkBalanceAgent` (`backend/agent.py`) coordinates every step:

| Module | File | Responsibility |
|---|---|---|
| Risk analysis | `risk.py` | Workload risk (assigned ÷ capacity), task delay risk, skill/capacity matching – **rule-based, not trained burnout prediction** |
| Optimization | `optimizer.py` | Current vs Minimum vs Balanced allocation; hard rules: skill match + capacity |
| Explanation | `gemini_service.py` | Gemini **explains** Python's numbers (never assigns). Template fallback if Gemini is unavailable/invalid |
| Approval + tracking | `agent.py` | Approve / Reject / Modify; assignments change only here; before / projected / actual |

Flow: Analyze Workforce → Detect Risks → Optimize Tasks → Compare Strategies → Gemini Explanation → Manager Approval → Update Assignments → Track Results.

Sample data note: "Assigned" hours = other commitments (meetings, support…) + assigned task hours, so
Arun 50h (20 + 30), Bala 30h (22 + 8), Kavi 20h (20 + 0), Divya 35h (29 + 6). Note ML Integration is assigned to Arun, who has no ML skill – the agent flags it.

## Run on Windows (PowerShell) – two terminals

### Terminal 1 – backend
```powershell
cd workbalance\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1          # if blocked: Set-ExecutionPolicy -Scope Process Bypass
pip install -r requirements.txt
Copy-Item .env.example .env           # then put your key in .env: GEMINI_API_KEY=...
python test_flow.py                   # optional: tests the whole agent flow, no server/key needed
uvicorn main:app --reload --port 8000
```
Check: http://localhost:8000/api/health and http://localhost:8000/docs

### Terminal 2 – frontend
```powershell
cd workbalance\frontend
npm install
npm run dev
```
Open http://localhost:5173

## Demo script (2 minutes)
1. **Dashboard** – Arun is at 125% (High), Data Processing is predicted delayed, ML Integration has a skill mismatch.
2. **AI Agent → Analyze Workforce** – see risks, matching table, three strategies, explanation (badge shows Gemini or Fallback).
3. Select a strategy → **Approve** (or **Modify** → Validate & preview → Apply, or **Reject**). Rule-breaking modifications are blocked by the backend.
4. **Dashboard** now shows updated assignments. **Feedback** shows Before / Projected / Actual.
5. **Tasks → ✔** to log real completion data (shown separately as recorded outcomes).
6. Sidebar → *Reset sample data* to demo again.

## Without a Gemini key
Everything works; the explanation card shows "Fallback (template)". With a key, set `GEMINI_MODEL` in `.env` if your account uses another model.

## API summary
`GET /api/dashboard` · `POST /api/agent/run` · `POST /api/agent/preview|approve|modify|reject` · `GET /api/feedback` · CRUD `/api/employees`, `/api/tasks` · `POST /api/reset`
