"""Rule-based risk analysis (NOT a trained burnout/delay model). All numbers come from Python."""
from statistics import pstdev

PRIORITY_ORDER = {"High": 0, "Medium": 1, "Low": 2}


def clamp(v, lo=0.0, hi=100.0):
    return max(lo, min(hi, v))


def has_skill(emp, skill):
    return bool(emp) and skill.strip().lower() in [s.strip().lower() for s in emp["skills"]]


def open_tasks(tasks):
    return [t for t in tasks if t.get("status", "open") == "open"]


def level(score):
    return "High" if score >= 70 else "Medium" if score >= 40 else "Low"


def workload_status(util):
    if util > 1.0:
        return "Overloaded"
    if util >= 0.85:
        return "Near capacity"
    if util < 0.6:
        return "Underutilized"
    return "Balanced"


def analyze(employees, tasks):
    """Workload risk = f(assigned/capacity). Delay risk = f(deadline vs estimated finish, utilization, skill match)."""
    T = open_tasks(tasks)
    emp = {e["id"]: e for e in employees}
    task_hours = {e["id"]: 0.0 for e in employees}
    for t in T:
        if t.get("assignee") in task_hours:
            task_hours[t["assignee"]] += t["hours"]

    emp_rows, util_of = [], {}
    for e in employees:
        assigned = e["other_hours"] + task_hours[e["id"]]
        cap = max(e["capacity"], 1)
        util = assigned / cap
        util_of[e["id"]] = (util, assigned, cap)
        score = round(clamp((util - 0.6) / 0.7 * 100))   # 60% util -> 0, 130% util -> 100
        emp_rows.append({
            "id": e["id"], "name": e["name"],
            "email": e.get("email", ""), "role": e.get("role", ""),
            "department": e.get("department", ""), "experience": e.get("experience", ""),
            "joined_at": e.get("joined_at", ""),
            "skills": e["skills"], "capacity": e["capacity"],
            "other_hours": e["other_hours"], "task_hours": round(task_hours[e["id"]], 1),
            "assigned_hours": round(assigned, 1), "utilization": round(util * 100, 1),
            "free_hours": round(cap - assigned, 1), "overload_hours": round(max(0, assigned - cap), 1),
            "risk_score": score, "risk_level": "High" if util > 1.0 else "Medium" if util >= 0.85 else "Low",
            "status": workload_status(util),
        })

    task_rows = []
    by_emp = {}
    for t in T:
        by_emp.setdefault(t.get("assignee") or "", []).append(t)
    for eid, ts in by_emp.items():
        e = emp.get(eid)
        ts.sort(key=lambda t: (t["deadline_days"], PRIORITY_ORDER.get(t["priority"], 1)))
        cum = 0.0
        for t in ts:
            base = {"id": t["id"], "name": t["name"], "skill": t["skill"], "hours": t["hours"],
                    "project_id": t.get("project_id"), "assignee": eid,
                    "assignee_name": e["name"] if e else "Unassigned",
                    "deadline_days": t["deadline_days"], "priority": t["priority"]}
            if not e:
                task_rows.append({**base, "skill_match": False, "est_days": None, "slack_days": None,
                                  "delay_risk_score": 100, "delay_level": "High",
                                  "predicted_delayed": True, "status": "Unassigned"})
                continue
            util, assigned, cap = util_of[eid]
            cum += t["hours"]
            daily = cap / 5.0
            eff = daily * min(1.0, cap / assigned) if assigned > 0 else daily   # overload dilutes focus time
            est = cum / eff
            ratio = est / max(t["deadline_days"], 0.5)
            match = has_skill(e, t["skill"])
            score = round(clamp(ratio * 70 + max(0, util - 0.85) * 60 + (0 if match else 15)))
            delayed = est > t["deadline_days"]
            task_rows.append({**base, "skill_match": match, "est_days": round(est, 1),
                              "slack_days": round(t["deadline_days"] - est, 1),
                              "delay_risk_score": score, "delay_level": level(score),
                              "predicted_delayed": delayed,
                              "status": "Likely delayed" if delayed else "At risk" if score >= 70 else "On track"})
    task_rows.sort(key=lambda r: -r["delay_risk_score"])

    utils = [r["utilization"] for r in emp_rows] or [0]
    summary = {
        "employees": len(emp_rows), "open_tasks": len(T),
        "total_task_hours": round(sum(t["hours"] for t in T), 1),
        "overloaded": sum(1 for r in emp_rows if r["utilization"] > 100),
        "high_risk_employees": [r["name"] for r in emp_rows if r["risk_level"] == "High"],
        "high_risk_count": sum(1 for r in emp_rows if r["risk_level"] == "High"),
        "delayed_tasks": sum(1 for r in task_rows if r["predicted_delayed"]),
        "high_delay_risk_tasks": sum(1 for r in task_rows if r["delay_level"] == "High"),
        "skill_mismatches": sum(1 for r in task_rows if not r["skill_match"]),
        "avg_utilization": round(sum(utils) / len(utils), 1),
        "max_utilization": round(max(utils), 1),
        "util_std": round(pstdev(utils), 1) if len(utils) > 1 else 0.0,
        "avg_delay_risk": round(sum(r["delay_risk_score"] for r in task_rows) / len(task_rows), 1) if task_rows else 0.0,
    }
    return {"employees": emp_rows, "tasks": task_rows, "summary": summary}


def matching(employees, tasks):
    """Skill + capacity matching: who could take each open task without exceeding capacity."""
    T = open_tasks(tasks)
    load = {e["id"]: e["other_hours"] for e in employees}
    for t in T:
        if t.get("assignee") in load:
            load[t["assignee"]] += t["hours"]
    out = []
    for t in T:
        cands = []
        for e in employees:
            current = t.get("assignee") == e["id"]
            free = e["capacity"] - (load[e["id"]] - (t["hours"] if current else 0))
            skill = has_skill(e, t["skill"])
            cands.append({"employee_id": e["id"], "name": e["name"], "skill_match": skill,
                          "free_hours": round(free, 1), "fits": skill and free >= t["hours"], "current": current})
        out.append({
            "task_id": t["id"],
            "task": t["name"],
            "project_id": t.get("project_id"),
            "skill": t["skill"],
            "hours": t["hours"],
            "candidates": cands,
        })
    return out
