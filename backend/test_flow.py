"""Runs the full flow without needing FastAPI:  python test_flow.py"""
import os
os.environ["GEMINI_API_KEY"] = ""
from agent import WorkBalanceAgent, AgentError
from test_fixtures import seed_sample_workload

a = WorkBalanceAgent()
seed_sample_workload(a)
an = a.analyze()
print("ASSIGNED:", {r["name"]: r["assigned_hours"] for r in an["employees"]})
assert {r["name"]: r["assigned_hours"] for r in an["employees"]} == {"Arun": 50, "Bala": 30, "Kavi": 20, "Divya": 35}
print("SUMMARY:", an["summary"])
for t in an["tasks"]: print("  ", t["name"], t["assignee_name"], t["est_days"], "/", t["deadline_days"], t["delay_level"], t["status"])

p = a.run()
print("\nRECOMMENDED:", p["recommended"], "| explanation source:", p["explanation_source"])
for s in p["strategies"]:
    m = s["metrics"]
    print(f"  {s['key']:9} score={m['score']:6} over={m['overloaded']} delayed={m['delayed_tasks']} mism={m['skill_mismatches']} max={m['max_utilization']} std={m['util_std']} moves={[(x['task'],x['from_name'],x['to_name']) for x in s['moves']]}")
assert p["recommended"] == "balanced"

# nothing changes before approval
assert [t["assignee"] for t in a.tasks] == ["e1", "e2", "e1", "e4", "e1"]

# modify that breaks rules must be rejected (UI Design -> Bala lacks UIUX)
try: a.preview("balanced", {"t4": "e2"}); raise SystemExit("rule violation not caught")
except AgentError as e: print("\nBLOCKED:", e.errors)
try: a.preview("balanced", {"t2": "e4"}); raise SystemExit("capacity violation not caught")
except AgentError as e: print("BLOCKED:", e.errors)

rec = a.decide("approve", "balanced")
print("\nDECISION:", rec["decision"], [(m["task"], m["to_name"]) for m in rec["moves"]])
print("ACTUAL  :", {r["name"]: r["utilization"] for r in a.analyze()["employees"]})
assert a.task("t3")["assignee"] == "e3"
try: a.decide("approve"); raise SystemExit("double approve")
except AgentError as e: print("BLOCKED:", e)

# reject + modify paths
a2 = WorkBalanceAgent(); seed_sample_workload(a2); a2.run(); a2.decide("reject")
assert [t["assignee"] for t in a2.tasks] == ["e1", "e2", "e1", "e4", "e1"]
a3 = WorkBalanceAgent(); seed_sample_workload(a3); a3.run()
r3 = a3.decide("modify", "balanced", {"t5": "e3"})
print("MODIFIED:", [(m["task"], m["to_name"]) for m in r3["moves"]], r3["actual"]["summary"]["max_utilization"])
a3.complete("t1", 3, 11); print("FEEDBACK outcomes:", a3.feedback()["outcomes"])
print("\nALL CHECKS PASSED")
