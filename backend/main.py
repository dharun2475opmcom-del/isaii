from typing import Dict, List, Literal, Optional
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

import email_service
import gemini_service
from agent import AgentError, agent

app = FastAPI(title="WorkBalance API", version="1.1")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(AgentError)
async def agent_error(_, e: AgentError):
    return JSONResponse(status_code=e.status, content={"detail": str(e), "errors": e.errors})


class EmployeeIn(BaseModel):
    name: str = Field(min_length=1)
    email: str = ""
    role: str = ""
    department: str = ""
    experience: str = ""
    skills: List[str]
    capacity: float = Field(gt=0)
    other_hours: float = Field(default=0, ge=0)
    auto_assign: bool = True


class TaskIn(BaseModel):
    name: str = Field(min_length=1)
    skill: str = Field(min_length=1)
    project_id: str = Field(min_length=1)
    hours: float = Field(gt=0)
    assignee: str = ""
    deadline_days: float = Field(gt=0)
    priority: str = "Medium"
    auto_assign: bool = False


class ProjectIn(BaseModel):
    name: str = Field(min_length=1)
    client: str = ""
    description: str = ""
    start_date: str = ""
    due_date: str = ""
    status: Literal["active", "completed"] = "active"


class DecisionIn(BaseModel):
    strategy: Optional[str] = None
    overrides: Dict[str, str] = {}
    note: str = ""


class CompleteIn(BaseModel):
    actual_days: float = Field(ge=0)
    actual_hours: float = Field(ge=0)


class SmtpSettingsIn(BaseModel):
    host: str = Field(min_length=1)
    port: int = Field(default=587, gt=0)
    user: str = ""
    password: str = ""
    from_email: str = ""
    use_tls: bool = True


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "gemini_configured": gemini_service.configured(),
        "smtp_configured": email_service.configured(),
        "database": "sqlite",
    }


@app.get("/api/state")
def state():
    return {"employees": agent.employees, "projects": agent.project_overview(), "tasks": agent.tasks}


@app.post("/api/reset")
def reset():
    agent.reset()
    return {"ok": True}


@app.get("/api/dashboard")
def dashboard():
    result = agent.analyze()
    result["projects"] = agent.project_overview()
    return result


# ---- projects ----
@app.get("/api/projects")
def projects():
    return agent.project_overview()


@app.post("/api/projects")
def add_project(p: ProjectIn):
    return agent.add_project(p.model_dump())


@app.put("/api/projects/{pid}")
def edit_project(pid: str, p: ProjectIn):
    return agent.update_project(pid, p.model_dump())


@app.delete("/api/projects/{pid}")
def delete_project(pid: str):
    agent.delete_project(pid)
    return {"ok": True}


# ---- employees / tasks (persisted to SQLite) ----
@app.post("/api/employees")
def add_employee(e: EmployeeIn):
    payload = e.model_dump()
    auto_assign = payload.pop("auto_assign", True)
    res = agent.register_employee(payload, auto_assign=auto_assign)
    return {**res["employee"], "auto_assignment": res["auto_assignment"]}


@app.put("/api/employees/{eid}")
def edit_employee(eid: str, e: EmployeeIn):
    payload = e.model_dump()
    payload.pop("auto_assign", None)
    return agent.update_employee(eid, payload)


@app.delete("/api/employees/{eid}")
def delete_employee(eid: str):
    agent.delete_employee(eid)
    return {"ok": True}


@app.post("/api/agent/auto-assign/{eid}")
def auto_assign_employee_route(eid: str):
    return agent.auto_assign_for_employee(eid, source="manual")


@app.post("/api/tasks")
def add_task(t: TaskIn):
    payload = t.model_dump()
    auto_assign = payload.pop("auto_assign", False)
    return agent.add_task(payload, auto_assign=auto_assign)


@app.put("/api/tasks/{tid}")
def edit_task(tid: str, t: TaskIn):
    payload = t.model_dump()
    payload.pop("auto_assign", None)
    return agent.update_task(tid, payload)


@app.delete("/api/tasks/{tid}")
def delete_task(tid: str):
    agent.delete_task(tid)
    return {"ok": True}


@app.post("/api/tasks/{tid}/complete")
def complete_task(tid: str, c: CompleteIn):
    return agent.complete(tid, c.actual_days, c.actual_hours)


# ---- the agent ----
@app.post("/api/agent/run")
def run_agent():
    return agent.run()


@app.get("/api/agent/proposal")
def get_proposal():
    return agent.proposal


@app.get("/api/agent/history")
def get_history():
    return agent.history[::-1]


@app.post("/api/agent/preview")
def preview(d: DecisionIn):
    return agent.preview(d.strategy, d.overrides)


@app.post("/api/agent/approve")
def approve(d: DecisionIn):
    return agent.decide("approve", d.strategy, None, d.note)


@app.post("/api/agent/modify")
def modify(d: DecisionIn):
    return agent.decide("modify", d.strategy, d.overrides, d.note)


@app.post("/api/agent/reject")
def reject(d: DecisionIn):
    return agent.decide("reject", None, None, d.note)


@app.get("/api/feedback")
def feedback():
    return agent.feedback()


@app.get("/api/emails")
def emails():
    return {
        "smtp_configured": email_service.configured(),
        "smtp": email_service.get_smtp_info(),
        "emails": agent.emails,
    }


@app.post("/api/emails/resend-pending")
def resend_pending_emails():
    return agent.resend_pending_emails()


@app.post("/api/emails/{mid}/resend")
def resend_email(mid: str):
    return agent.resend_email(mid)


@app.post("/api/settings/smtp")
def save_smtp(s: SmtpSettingsIn):
    info = email_service.save_smtp_settings(
        host=s.host,
        port=s.port,
        user=s.user,
        password=s.password,
        from_email=s.from_email,
        use_tls=s.use_tls,
    )
    return {"ok": True, "smtp": info}
