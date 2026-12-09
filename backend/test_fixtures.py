"""Deterministic workload data for tests and the optional flow check only.
'other_hours' = non-reassignable commitments (meetings, support, ...) so that
assigned = other_hours + hours of assigned tasks matches the brief:
Arun 50h, Bala 30h, Kavi 20h, Divya 35h."""
import copy

SAMPLE_EMPLOYEES = [
    {
        "id": "e1",
        "name": "Arun",
        "email": "arun@workbalance.io",
        "role": "Backend Engineer",
        "department": "Engineering",
        "experience": "Senior",
        "skills": ["Python", "SQL"],
        "capacity": 40,
        "other_hours": 20,
        "joined_at": "2026-01-10T09:00:00",
    },
    {
        "id": "e2",
        "name": "Bala",
        "email": "bala@workbalance.io",
        "role": "Frontend Developer",
        "department": "Engineering",
        "experience": "Mid",
        "skills": ["React", "JavaScript"],
        "capacity": 40,
        "other_hours": 22,
        "joined_at": "2026-02-15T09:00:00",
    },
    {
        "id": "e3",
        "name": "Kavi",
        "email": "kavi@workbalance.io",
        "role": "ML Engineer",
        "department": "Data & AI",
        "experience": "Senior",
        "skills": ["Python", "ML"],
        "capacity": 40,
        "other_hours": 20,
        "joined_at": "2026-03-01T09:00:00",
    },
    {
        "id": "e4",
        "name": "Divya",
        "email": "divya@workbalance.io",
        "role": "Product Designer",
        "department": "Design",
        "experience": "Mid",
        "skills": ["React", "UIUX"],
        "capacity": 40,
        "other_hours": 29,
        "joined_at": "2026-04-12T09:00:00",
    },
]

SAMPLE_PROJECTS = [
    {
        "id": "pr1",
        "name": "WorkBalance Platform Launch",
        "client": "Internal",
        "description": "Build and launch the workforce optimization platform.",
        "start_date": "2026-01-01",
        "due_date": "2026-12-31",
        "status": "active",
        "created_at": "2026-01-01T09:00:00",
    },
]

SAMPLE_TASKS = [
    {"id": "t1", "project_id": "pr1", "name": "Backend API",     "skill": "Python", "hours": 10, "assignee": "e1", "deadline_days": 4, "priority": "High",   "status": "open"},
    {"id": "t2", "project_id": "pr1", "name": "Dashboard",       "skill": "React",  "hours": 8,  "assignee": "e2", "deadline_days": 5, "priority": "Medium", "status": "open"},
    {"id": "t3", "project_id": "pr1", "name": "ML Integration",  "skill": "ML",     "hours": 12, "assignee": "e1", "deadline_days": 3, "priority": "High",   "status": "open"},
    {"id": "t4", "project_id": "pr1", "name": "UI Design",       "skill": "UIUX",   "hours": 6,  "assignee": "e4", "deadline_days": 5, "priority": "Low",    "status": "open"},
    {"id": "t5", "project_id": "pr1", "name": "Data Processing", "skill": "Python", "hours": 8,  "assignee": "e1", "deadline_days": 4, "priority": "Medium", "status": "open"},
]


def seed_sample_workload(agent):
    employees = copy.deepcopy(SAMPLE_EMPLOYEES)
    projects = copy.deepcopy(SAMPLE_PROJECTS)
    tasks = copy.deepcopy(SAMPLE_TASKS)
    agent.db.reset_seed(
        employees,
        projects,
        tasks,
        {"e": len(employees), "pr": len(projects), "t": len(tasks), "d": 0, "p": 0, "m": 0},
    )
    seq = agent.db.get_meta("seq", {})
    agent.db.set_meta(
        "seq",
        {**seq, "e": len(employees), "pr": len(projects), "t": len(tasks)},
    )
    analysis = agent.analyze()
    agent.db.set_meta(
        "baseline",
        {
            "summary": analysis["summary"],
            "utilization": [
                {"name": row["name"], "utilization": row["utilization"]}
                for row in analysis["employees"]
            ],
        },
    )
