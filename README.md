# WorkBalance – AI-Powered Workforce Optimization Agent

React + Vite + Tailwind • FastAPI • Gemini API • MongoDB project and workforce data

## Architecture
One central `WorkBalanceAgent` (`backend/agent.py`) coordinates every step:

| Module | File | Responsibility |
|---|---|---|
| Risk analysis | `risk.py` | Workload risk (assigned ÷ capacity), task delay risk, skill/capacity matching – **rule-based, not trained burnout prediction** |
| Optimization | `optimizer.py` | Current vs Minimum vs Balanced allocation; hard rules: skill match + capacity |
| Project tracking | `database.py`, `main.py` | MongoDB persistence for projects, tasks, accounts, and workforce data |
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
Copy-Item .env.example .env           # configure MONGODB_URI and GEMINI_API_KEY in .env
# For an existing SQLite installation, copy its data once (SQLite remains unchanged):
python migrate_sqlite_to_mongodb.py
# For a new installation instead, create the first admin account:
python create_admin.py --database workbalance
uvicorn main:app --reload --port 8000
```
Create an Atlas cluster, allow your machine's IP in Atlas Network Access, and create a database user. Put the Atlas connection URI in `backend/.env` as `MONGODB_URI` (URL-encode special characters in its password). Set `MONGODB_DATABASE=workbalance`. If your old SQLite database is elsewhere, use `python migrate_sqlite_to_mongodb.py --sqlite D:\path\to\workbalance.db`. The migration refuses a non-empty MongoDB database and can safely be rerun after an interrupted copy. It never deletes the SQLite source.

To run backend tests, install test-only dependencies with `pip install -r requirements-dev.txt`, then run `python -m pytest`. Tests use an in-memory MongoDB mock and do not require Atlas.

Check: http://localhost:8000/api/health and http://localhost:8000/docs. The health endpoint verifies MongoDB connectivity.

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
Managers can create, update, and delete employee profiles across the organization from **Employee Management**; admins can do the same from **Employees**. Adding an employee creates a linked employee login and emails the generated temporary credentials to the employee. If an unlinked employee login already exists for the email, the new profile is linked to it; a deactivated employee login is reactivated and given a new temporary password. Configure SMTP in `backend/.env` (or the admin email settings) for delivery; the UI reports if delivery is unavailable or fails. The employee must set a new password at first sign-in before accessing the rest of the app. Creating an employee account in **User Management** also creates and links a workload profile automatically. Updating a profile syncs the linked login details, and deleting a profile deactivates the linked account and revokes its refresh sessions. Existing manager project and task permissions remain scoped as before.

For a Render deployment, configure `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, and `SMTP_PASS` in the backend web service's **Environment** settings (use a Gmail App Password when using Gmail). `SMTP_FROM` is optional and defaults to `SMTP_USER`; `SMTP_USE_TLS` defaults to `true`. A local `backend/.env` file is not deployed to Render. Never commit SMTP credentials to the repository.

## API summary
`GET /api/dashboard` · CRUD `/api/projects` · CRUD `/api/tasks` (each task requires an active `project_id`) · `POST /api/agent/run` · `POST /api/agent/preview|approve|modify|reject` · `GET /api/feedback` · `GET /api/manager/employees` · CRUD `/api/employees` · `POST /api/auth/first-login-password` · `POST /api/reset`
