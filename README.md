# WorkBalance – AI-Powered Workforce Optimization Agent

React + Vite + Tailwind • FastAPI • Gemini API • SQLite project and workforce data

## Architecture
One central `WorkBalanceAgent` (`backend/agent.py`) coordinates every step:

| Module | File | Responsibility |
|---|---|---|
| Risk analysis | `risk.py` | Workload risk (assigned ÷ capacity), task delay risk, skill/capacity matching – **rule-based, not trained burnout prediction** |
| Optimization | `optimizer.py` | Current vs Minimum vs Balanced allocation; hard rules: skill match + capacity |
| Project tracking | `database.py`, `main.py` | Projects, task-to-project links, active/completed status and delivery progress |
| Explanation | `gemini_service.py` | Gemini **explains** Python's numbers (never assigns). Template fallback if Gemini is unavailable/invalid |
| Approval + tracking | `agent.py` | Approve / Reject / Modify; assignments change only here; before / projected / actual |

Flow: Analyze Workforce → Detect Risks → Optimize Tasks → Compare Strategies → Gemini Explanation → Manager Approval → Update Assignments → Track Results.

Tasks must belong to an active project. The agent considers open work across all active projects together; projects marked completed are excluded. A project can only be marked completed after its tasks are done. The Projects page and dashboard show pending/completed task counts and progress.

New installations start with no employees, projects, or tasks. Add a project, register employees, and create project tasks before running workforce analysis. Deterministic demo fixtures are used only by backend tests.

## Run on Windows (PowerShell) – two terminals

### Terminal 1 – backend
```powershell
cd workbalance\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1          # if blocked: Set-ExecutionPolicy -Scope Process Bypass
pip install -r requirements.txt
Copy-Item .env.example .env           # then put your key in .env: GEMINI_API_KEY=...
python -m pytest                      # optional: run backend tests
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

## Without a Gemini key
Everything works; the explanation card shows "Fallback (template)". With a key, set `GEMINI_MODEL` in `.env` if your account uses another model.

The admin settings page can clear workload records while preserving user accounts and audit logs.

## Employee profiles and logins
Managers can create, update, and delete employee profiles across the organization from **Employee Management**; admins can do the same from **Employees**. Adding an employee creates a linked employee login and emails the generated temporary credentials to the employee. Configure SMTP in `backend/.env` (or the admin email settings) for delivery; the UI reports if delivery is unavailable or fails. The employee must set a new password at first sign-in before accessing the rest of the app. Creating an employee account in **User Management** also creates and links a workload profile automatically. Updating a profile syncs the linked login details, and deleting a profile deactivates the linked account and revokes its refresh sessions. Existing manager project and task permissions remain scoped as before.

## API summary
`GET /api/dashboard` · CRUD `/api/projects` · CRUD `/api/tasks` (each task requires an active `project_id`) · `POST /api/agent/run` · `POST /api/agent/preview|approve|modify|reject` · `GET /api/feedback` · `GET /api/manager/employees` · CRUD `/api/employees` · `POST /api/auth/first-login-password` · `POST /api/reset`
