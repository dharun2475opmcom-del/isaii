"""The ONE central WorkBalance AI Agent. It coordinates: database access -> risk analysis
-> matching -> optimization -> auto-assignment for new employees -> Gemini explanation
-> manager decision -> assignment update -> result tracking."""
from datetime import datetime
import uuid
import email_service
import gemini_service
from database import DEFAULT_DB_NAME, Database
from optimizer import auto_assign_employee, evaluate, optimize, validate_allocation
from risk import analyze, matching


class AgentError(Exception):
    def __init__(self, msg, status=400, errors=None):
        super().__init__(msg)
        self.status, self.errors = status, errors or []


def _now():
    return datetime.now().isoformat(timespec="seconds")


def _snap(a):
    return {
        "summary": a["summary"],
        "utilization": [{"name": r["name"], "utilization": r["utilization"]} for r in a["employees"]],
    }


class WorkBalanceAgent:
    def __init__(self, database_name: str = None, client=None):
        # Unnamed instances use an isolated database, while the app uses DEFAULT_DB_NAME.
        self.db = Database(database_name or f"workbalance_test_{uuid.uuid4().hex}", client=client)
        if database_name is None or self.db.is_empty():
            self.reset()

    def reset(self):
        self.db.reset_seed(
            [],
            [],
            [],
            {"e": 0, "pr": 0, "t": 0, "d": 0, "p": 0, "m": 0},
        )
        self.db.set_meta("baseline", _snap(self.analyze()))

    def close(self):
        self.db.close()

    # ---- live database views ----
    @property
    def employees(self):
        return self.db.get_employees()

    @property
    def tasks(self):
        return self.db.get_tasks()

    @property
    def projects(self):
        return self.db.get_projects()

    @property
    def active_tasks(self):
        active_ids = {p["id"] for p in self.projects if p["status"] == "active"}
        return [t for t in self.tasks if t["project_id"] in active_ids]

    def project_overview(self, project_ids=None):
        tasks_by_project = {}
        for task in self.tasks:
            tasks_by_project.setdefault(task["project_id"], []).append(task)
        result = []
        for project in self.projects:
            if project_ids is not None and project["id"] not in project_ids:
                continue
            tasks = tasks_by_project.get(project["id"], [])
            completed = sum(1 for task in tasks if task["status"] == "done")
            pending = sum(1 for task in tasks if task["status"] != "done")
            result.append(
                {
                    **project,
                    "total_tasks": len(tasks),
                    "completed_tasks": completed,
                    "pending_tasks": pending,
                    "progress": round(completed / len(tasks) * 100) if tasks else (100 if project["status"] == "completed" else 0),
                }
            )
        return result

    @property
    def history(self):
        return self.db.get_history()

    @property
    def emails(self):
        return self.db.get_emails()

    @property
    def proposal(self):
        return self.db.get_meta("proposal", None)

    @proposal.setter
    def proposal(self, value):
        self.db.set_meta("proposal", value)

    @property
    def version(self):
        return self.db.get_meta("version", 0)

    @property
    def baseline(self):
        return self.db.get_meta("baseline", _snap(self.analyze()))

    # ---- data management ----
    def touch(self):
        self.db.set_meta("version", self.version + 1)

    def next_id(self, p):
        return self.db.next_id(p)

    def emp(self, eid):
        return self.db.get_employee(eid)

    def task(self, tid):
        return self.db.get_task(tid)

    def add_project(self, payload: dict):
        row = {
            "id": self.next_id("pr"),
            **payload,
            "name": payload["name"].strip(),
            "client": payload.get("client", "").strip(),
            "description": payload.get("description", "").strip(),
            "created_at": _now(),
        }
        created = self.db.insert_project(row)
        self.touch()
        return created

    def update_project(self, pid: str, payload: dict):
        project = self.db.get_project(pid)
        if not project:
            raise AgentError("Project not found", 404)
        if payload["status"] == "completed":
            pending = [t for t in self.tasks if t["project_id"] == pid and t["status"] != "done"]
            if pending:
                raise AgentError("Complete or reassign all pending tasks before completing this project.", 409)
        fields = {
            **payload,
            "name": payload["name"].strip(),
            "client": payload.get("client", "").strip(),
            "description": payload.get("description", "").strip(),
        }
        updated = self.db.update_project(pid, fields)
        self.touch()
        return updated

    def delete_project(self, pid: str):
        if not self.db.get_project(pid):
            raise AgentError("Project not found", 404)
        if any(t["project_id"] == pid for t in self.tasks):
            raise AgentError("Move or delete this project's tasks before deleting the project.", 409)
        self.db.delete_project(pid)
        self.touch()

    def _active_project(self, project_id: str):
        project = self.db.get_project(project_id)
        if not project:
            raise AgentError("Select an existing project for this task.", 400)
        if project["status"] != "active":
            raise AgentError("Tasks can only be added to active projects.", 409)
        return project

    def register_employee(self, payload: dict, auto_assign: bool = True):
        """Admin registers a new employee's name, details, and skills in the database.
        When auto_assign is True, the agent immediately accesses the database and
        assigns matching open tasks to the new employee."""
        skills = [x.strip() for x in payload.get("skills", []) if x.strip()]
        row = {
            "id": self.next_id("e"),
            "name": payload["name"].strip(),
            "email": payload.get("email", "").strip(),
            "role": payload.get("role", "").strip(),
            "department": payload.get("department", "").strip(),
            "experience": payload.get("experience", "").strip(),
            "skills": skills,
            "capacity": float(payload["capacity"]),
            "other_hours": float(payload.get("other_hours", 0)),
            "joined_at": _now(),
        }
        created = self.db.insert_employee(row)
        self.touch()
        auto_result = self.auto_assign_for_employee(created["id"], source="onboarding") if auto_assign else None
        return {"employee": created, "auto_assignment": auto_result}

    def update_employee(self, eid: str, payload: dict):
        if not self.emp(eid):
            raise AgentError("Employee not found", 404)
        skills = [x.strip() for x in payload.get("skills", []) if x.strip()]
        fields = {**payload, "skills": skills}
        updated = self.db.update_employee(eid, fields)
        self.touch()
        return updated

    def delete_employee(self, eid: str):
        if not self.emp(eid):
            raise AgentError("Employee not found", 404)
        if any(t["assignee"] == eid and t["status"] != "done" for t in self.tasks):
            raise AgentError("Employee still has open tasks. Reallocate them first.", 409)
        self.db.delete_employee(eid)
        self.touch()

    def add_task(self, payload: dict, auto_assign: bool = False):
        project_id = (payload.get("project_id") or "").strip()
        self._active_project(project_id)
        if payload.get("assignee") and not self.emp(payload["assignee"]):
            raise AgentError("Unknown assignee", 400)
        row = {"id": self.next_id("t"), **payload, "project_id": project_id, "status": "open"}
        created = self.db.insert_task(row)
        self.touch()
        # If created unassigned and auto_assign is requested, find best qualified employee with room
        if auto_assign and not created.get("assignee"):
            self._auto_assign_single_task(created["id"])
            created = self.task(created["id"])
        return created

    def update_task(self, tid: str, payload: dict):
        existing = self.task(tid)
        if not existing:
            raise AgentError("Task not found", 404)
        d = dict(payload)
        d.pop("assignee", None)  # existing assignments change via approval or agent auto-assign
        project_id = (d.get("project_id") or "").strip()
        project = self.db.get_project(project_id)
        if not project:
            raise AgentError("Select an existing project for this task.", 400)
        if project["status"] != "active" and not (
            existing["status"] == "done" and project_id == existing["project_id"]
        ):
            raise AgentError("Open tasks can only belong to active projects.", 409)
        d["project_id"] = project_id
        updated = self.db.update_task(tid, d)
        self.touch()
        return updated

    def delete_task(self, tid: str):
        if not self.task(tid):
            raise AgentError("Task not found", 404)
        self.db.delete_task(tid)
        self.touch()

    def _notify_assignments(self, moves, default_reason="", assigned_by="WorkBalance AI Agent"):
        sent_records = []
        for mv in moves or []:
            eid = mv.get("to_id")
            tid = mv.get("task_id")
            if not eid or not tid:
                continue
            emp = self.emp(eid)
            task = self.task(tid)
            if not emp or not task:
                continue
            project = self.db.get_project(task["project_id"])
            if project:
                task = {**task, "project_name": project["name"]}
            reason = mv.get("reason") or default_reason
            result = email_service.send_task_assignment_email(
                emp, task, reason=reason, assigned_by=assigned_by
            )
            record = {
                "id": self.next_id("m"),
                "sent_at": _now(),
                "employee_id": emp["id"],
                "employee_name": emp["name"],
                "task_id": task["id"],
                "task_name": task["name"],
                **result,
            }
            self.db.insert_email(record)
            sent_records.append(record)
        return sent_records

    def resend_email(self, mid: str):
        mail = self.db.get_email(mid)
        if not mail:
            raise AgentError("Email record not found", 404)
        emp = self.emp(mail["employee_id"])
        recipient = (emp.get("email") if emp else mail.get("recipient_email")) or ""
        result = email_service.send_email_message(recipient, mail["subject"], mail["body"])
        return self.db.update_email_delivery(
            mid,
            recipient_email=result["recipient_email"],
            status=result["status"],
            provider=result["provider"],
            error=result["error"],
            sent_at=_now(),
        )

    def resend_pending_emails(self):
        pending = [m for m in self.emails if m["status"] in ("simulated", "failed", "skipped")]
        updated = [self.resend_email(m["id"]) for m in pending]
        return {
            "attempted": len(updated),
            "sent": sum(1 for m in updated if m["status"] == "sent"),
            "emails": updated,
        }

    def _auto_assign_single_task(self, tid: str):
        employees = self.db.get_employees()
        tasks = self.active_tasks
        t = next((x for x in tasks if x["id"] == tid), None)
        if not t or t.get("assignee"):
            return None
        from risk import has_skill
        load = {e["id"]: e["other_hours"] for e in employees}
        for tk in tasks:
            if tk.get("status", "open") != "done" and tk.get("assignee") in load:
                load[tk["assignee"]] += tk["hours"]
        cands = [
            e for e in employees
            if has_skill(e, t["skill"]) and load[e["id"]] + t["hours"] <= e["capacity"]
        ]
        if not cands:
            return None
        best = min(cands, key=lambda e: (load[e["id"]] + t["hours"]) / max(e["capacity"], 1))
        before = _snap(analyze(employees, tasks))
        assign = {tk["id"]: tk.get("assignee", "") for tk in tasks if tk.get("status", "open") != "done"}
        assign[tid] = best["id"]
        self.db.set_task_assignees({tid: best["id"]})
        self.touch()
        after_analysis = self.analyze()
        mv = {
            "task_id": tid,
            "task": t["name"],
            "project_id": t["project_id"],
            "hours": t["hours"],
            "from_id": "",
            "to_id": best["id"],
            "from_name": "Unassigned",
            "to_name": best["name"],
            "reason": f"Auto-assigned new task to least-utilized qualified employee ({best['name']})",
        }
        plan = evaluate(employees, tasks, assign)
        rec = {
            "id": self.next_id("d"),
            "proposal_id": None,
            "decided_at": _now(),
            "decision": "auto_assigned",
            "strategy": "new_task_auto_assign",
            "note": f"Auto-assigned new task '{t['name']}' to {best['name']}",
            "moves": [mv],
            "before": before,
            "projected": {"summary": plan["metrics"], "utilization": plan["utilization"]},
            "actual": _snap(after_analysis),
        }
        self.db.insert_decision(rec)
        rec["emails"] = self._notify_assignments([mv], assigned_by="WorkBalance AI Agent")
        return rec

    def auto_assign_for_employee(self, eid: str, source: str = "manual"):
        """Agent accesses the database, analyzes open tasks vs the employee's
        skills and capacity, and automatically assigns matching work to that employee."""
        employees = self.db.get_employees()
        tasks = self.active_tasks
        target = next((e for e in employees if e["id"] == eid), None)
        if not target:
            raise AgentError("Employee not found", 404)

        before_analysis = analyze(employees, tasks)
        before = _snap(before_analysis)
        plan = auto_assign_employee(employees, tasks, eid)
        moves = plan["moves"]

        if moves:
            errors = validate_allocation(employees, tasks, plan["assignments"])
            if errors:
                raise AgentError("Auto-assignment violates skill/capacity rules", 400, errors)
            # Persist updated task assignments in the database
            changed = {m["task_id"]: m["to_id"] for m in moves}
            self.db.set_task_assignees(changed)
            self.touch()
            after_analysis = self.analyze()
            after_snap = _snap(after_analysis)
            target_after = next((r for r in after_analysis["employees"] if r["id"] == eid), None)
            rec = {
                "id": self.next_id("d"),
                "proposal_id": None,
                "decided_at": _now(),
                "decision": "auto_assigned",
                "strategy": f"auto_assign_{source}",
                "note": f"Agent accessed database and automatically assigned {len(moves)} task(s) to {target['name']}",
                "moves": moves,
                "before": before,
                "projected": {"summary": plan["metrics"], "utilization": plan["utilization"]},
                "actual": after_snap,
            }
            self.db.insert_decision(rec)
            emails = self._notify_assignments(moves, assigned_by="WorkBalance AI Agent")
            task_list = ", ".join(f"{m['task']} ({m['hours']}h)" for m in moves)
            util_pct = target_after["utilization"] if target_after else 0
            email_note = ""
            if emails:
                sent_cnt = sum(1 for em in emails if em["status"] == "sent")
                sim_cnt = sum(1 for em in emails if em["status"] == "simulated")
                if sent_cnt:
                    email_note = f" Email sent to {target['email']}."
                elif sim_cnt:
                    email_note = f" Email notification logged for {target['email']} (SMTP outbox)."
                elif target.get("email"):
                    email_note = f" Email notification status: {emails[0]['status']}."
                else:
                    email_note = " Email skipped (no email address registered)."
            msg = (
                f"Agent accessed the database and automatically assigned {len(moves)} matching task(s) "
                f"to {target['name']}: {task_list}. Utilization is now {util_pct}%.{email_note}"
            )
            return {
                "employee_id": eid,
                "employee_name": target["name"],
                "assigned_count": len(moves),
                "hours_assigned": plan["metrics"]["hours_moved"],
                "moves": moves,
                "emails": emails,
                "utilization_after": util_pct,
                "decision_id": rec["id"],
                "message": msg,
            }

        target_now = next((r for r in before_analysis["employees"] if r["id"] == eid), None)
        util_pct = target_now["utilization"] if target_now else 0
        return {
            "employee_id": eid,
            "employee_name": target["name"],
            "assigned_count": 0,
            "hours_assigned": 0,
            "moves": [],
            "utilization_after": util_pct,
            "decision_id": None,
            "message": (
                f"Agent accessed the database for {target['name']} (skills: {', '.join(target['skills']) or 'none'}), "
                f"but no open tasks matched their skills and available capacity."
            ),
        }

    # ---- agent modules ----
    def analyze(self, project_ids=None, employee_ids=None):
        employees = self.employees
        if employee_ids is not None:
            employees = [e for e in employees if e["id"] in employee_ids]
        tasks = self.active_tasks
        if project_ids is not None:
            tasks = [t for t in tasks if t["project_id"] in project_ids]
        return analyze(employees, tasks)

    def run(self, project_ids=None, employee_ids=None):
        """Full pipeline. Reads database and produces a PENDING proposal; nothing is assigned yet."""
        employees = self.employees
        if employee_ids is not None:
            employees = [e for e in employees if e["id"] in employee_ids]
        tasks = self.active_tasks
        if project_ids is not None:
            tasks = [t for t in tasks if t["project_id"] in project_ids]
        analysis = analyze(employees, tasks)
        strategies, rec = optimize(employees, tasks)
        explanation, source = gemini_service.explain(analysis, strategies, rec)
        prop = {
            "id": self.next_id("p"),
            "created_at": _now(),
            "status": "pending",
            "version": self.version,
            "scope_project_ids": sorted(project_ids) if project_ids is not None else None,
            "analysis": analysis,
            "projects": self.project_overview(project_ids=project_ids),
            "matching": matching(employees, tasks),
            "strategies": strategies,
            "recommended": rec,
            "explanation": explanation,
            "explanation_source": source,
        }
        self.proposal = prop
        return prop

    def _pending(self):
        p = self.proposal
        if not p or p["status"] != "pending":
            raise AgentError("No pending proposal. Run the agent first.", 409)
        if p["version"] != self.version:
            raise AgentError("Employee/task data changed after the analysis. Re-run the agent.", 409)
        return p

    def _strategy(self, p, key):
        s = next((s for s in p["strategies"] if s["key"] == (key or p["recommended"])), None)
        if not s:
            raise AgentError("Unknown strategy")
        return s

    def preview(self, key, overrides):
        p = self._pending()
        s = self._strategy(p, key)
        employees = self.employees
        tasks = self.active_tasks
        task_ids = {t["id"] for t in tasks}
        assign = dict(s["assignments"])
        assign.update({k: v for k, v in (overrides or {}).items() if k in task_ids})
        errors = validate_allocation(employees, tasks, assign)
        if errors:
            raise AgentError("Allocation breaks skill/capacity rules", 400, errors)
        return evaluate(employees, tasks, assign)

    def decide(self, action, key=None, overrides=None, note=""):
        p = self._pending()
        before = _snap(self.analyze())
        rec = {"id": self.next_id("d"), "proposal_id": p["id"], "decided_at": _now(), "note": note, "before": before}
        if action == "reject":
            p["status"] = "rejected"
            self.proposal = p
            rec.update(decision="rejected", strategy=None, moves=[], projected=None, actual=before)
        else:
            s = self._strategy(p, key)
            plan = self.preview(key, overrides) if action == "modify" else s
            self.db.set_task_assignees(plan["assignments"])
            self.touch()
            after = self.analyze()
            p["status"] = "approved" if action == "approve" else "modified"
            self.proposal = p
            rec.update(
                decision=p["status"],
                strategy=s["key"],
                moves=plan["moves"],
                projected={"summary": s["metrics"], "utilization": s["utilization"]},
                actual=_snap(after),
            )
            rec["emails"] = self._notify_assignments(
                plan["moves"],
                default_reason=f"Assigned via '{s['name']}' optimization plan",
                assigned_by="WorkBalance AI Agent",
            )
        self.db.insert_decision(rec)
        return rec

    # ---- result tracking ----
    def update_task_progress(self, tid: str, progress: int, status: str = None, notes: str = None):
        t = self.task(tid)
        if not t:
            raise AgentError("Task not found", 404)
        if t.get("status") == "done":
            raise AgentError("Completed tasks cannot be reverted via progress update.", 409)
        clamped = max(0, min(100, int(progress)))
        fields = {"progress": clamped}
        if status in ("open", "in_progress"):
            fields["status"] = status
        elif clamped > 0 and t.get("status") == "open":
            fields["status"] = "in_progress"
        if notes is not None:
            fields["notes"] = notes.strip()
        updated = self.db.update_task(tid, fields)
        self.touch()
        return updated

    def complete(self, tid, actual_days, actual_hours):
        t = self.task(tid)
        if not t:
            raise AgentError("Task not found", 404)
        updated = self.db.update_task(
            tid,
            {"status": "done", "progress": 100, "actual_days": actual_days, "actual_hours": actual_hours},
        )
        self.touch()
        return updated

    def feedback(self):
        employees = self.employees
        tasks = self.tasks
        emp_map = {e["id"]: e for e in employees}
        done = [t for t in tasks if t.get("status") == "done"]
        outcomes = [
            {
                "task": t["name"],
                "assignee": emp_map.get(t["assignee"], {}).get("name", "?"),
                "estimated_hours": t["hours"],
                "actual_hours": t["actual_hours"],
                "deadline_days": t["deadline_days"],
                "actual_days": t["actual_days"],
                "on_time": t["actual_days"] <= t["deadline_days"],
            }
            for t in done
        ]
        return {
            "baseline": self.baseline,
            "current": _snap(analyze(employees, tasks)),
            "history": self.history[::-1],
            "outcomes": outcomes,
        }


agent = WorkBalanceAgent(DEFAULT_DB_NAME)
