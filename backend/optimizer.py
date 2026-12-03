"""Optimization engine. Python computes every allocation; hard rules:
 - never move a task to someone without the skill
 - never move a task to someone whose total load would exceed capacity"""
from itertools import product
from statistics import pstdev
from risk import PRIORITY_ORDER, analyze, has_skill, open_tasks

BRUTE_FORCE_LIMIT = 30000


def _loads(employees, T, assign):
    load = {e["id"]: e["other_hours"] for e in employees}
    for t in T:
        a = assign.get(t["id"])
        if a in load:
            load[a] += t["hours"]
    return load


def _moves(employees, T, current, assign):
    name = {e["id"]: e["name"] for e in employees}
    out = []
    for t in T:
        a, b = current.get(t["id"]), assign.get(t["id"])
        if a != b:
            out.append({"task_id": t["id"], "task": t["name"], "project_id": t.get("project_id"),
                        "hours": t["hours"], "from_id": a, "to_id": b,
                        "from_name": name.get(a, "Unassigned"), "to_name": name.get(b, "Unassigned")})
    return out


def validate_allocation(employees, tasks, assign):
    """Return list of rule violations for every task whose assignee differs from the current one."""
    T = open_tasks(tasks)
    emp = {e["id"]: e for e in employees}
    current = {t["id"]: t.get("assignee") for t in T}
    load = _loads(employees, T, assign)
    errors = []
    for t in T:
        new = assign.get(t["id"], current[t["id"]])
        if new == current[t["id"]]:
            continue
        e = emp.get(new)
        if not e:
            errors.append(f"{t['name']}: unknown employee")
        elif not has_skill(e, t["skill"]):
            errors.append(f"{t['name']}: {e['name']} lacks the required skill '{t['skill']}'")
        elif load[new] > e["capacity"]:
            errors.append(f"{t['name']}: {e['name']} would be over capacity ({load[new]:.0f}h / {e['capacity']:.0f}h)")
    return errors


def _full(assign, T):
    return {t["id"]: assign.get(t["id"], t.get("assignee")) for t in T}


def _minimum(employees, tasks):
    T = open_tasks(tasks)
    emp = {e["id"]: e for e in employees}
    assign = _full({}, T)
    load = _loads(employees, T, assign)
    # 1) place unassigned tasks on the least-utilised qualified person with room
    for t in T:
        if not assign[t["id"]]:
            c = [e for e in employees if has_skill(e, t["skill"]) and load[e["id"]] + t["hours"] <= e["capacity"]]
            if c:
                best = min(c, key=lambda e: (load[e["id"]] + t["hours"]) / e["capacity"])
                assign[t["id"]] = best["id"]
                load[best["id"]] += t["hours"]
    # 2) relieve overloaded people with the fewest / smallest moves
    for _ in range(len(T) * 2 + 1):
        over = sorted(((load[i] - emp[i]["capacity"], i) for i in load if load[i] > emp[i]["capacity"]), reverse=True)
        moved = False
        for excess, src in over:
            cands = [(t, e) for t in T if assign[t["id"]] == src for e in employees
                     if e["id"] != src and has_skill(e, t["skill"]) and load[e["id"]] + t["hours"] <= e["capacity"]]
            if not cands:
                continue
            fix = [c for c in cands if c[0]["hours"] >= excess]
            if fix:
                t, e = min(fix, key=lambda c: (c[0]["hours"], (load[c[1]["id"]] + c[0]["hours"]) / c[1]["capacity"]))
            else:
                t, e = max(cands, key=lambda c: (c[0]["hours"], -(load[c[1]["id"]] + c[0]["hours"]) / c[1]["capacity"]))
            assign[t["id"]] = e["id"]
            load[src] -= t["hours"]
            load[e["id"]] += t["hours"]
            moved = True
            break
        if not moved:
            break
    return assign


def _balanced(employees, tasks):
    T = open_tasks(tasks)
    emp = {e["id"]: e for e in employees}
    current = _full({}, T)
    options = {}
    for t in T:
        o = [current[t["id"]]] if current[t["id"]] else []
        o += [e["id"] for e in employees if has_skill(e, t["skill"]) and e["id"] not in o]
        options[t["id"]] = o or [current[t["id"]]]

    def key(assign):
        load = _loads(employees, T, assign)
        for t in T:  # hard rule: any moved task must land on someone with room
            a = assign[t["id"]]
            if a != current[t["id"]] and a in load and load[a] > emp[a]["capacity"]:
                return None
        utils = [load[i] / emp[i]["capacity"] * 100 for i in load]
        over = sum(1 for u in utils if u > 100)
        mism = sum(1 for t in T if not has_skill(emp.get(assign[t["id"]]), t["skill"]))
        unas = sum(1 for t in T if not assign[t["id"]])
        return (over, unas, mism, round(pstdev(utils), 2) if len(utils) > 1 else 0, sum(1 for t in T if assign[t["id"]] != current[t["id"]]))

    size = 1
    for t in T:
        size *= len(options[t["id"]])
    best, best_key = dict(current), key(current)
    if size <= BRUTE_FORCE_LIMIT:
        ids = [t["id"] for t in T]
        for combo in product(*[options[i] for i in ids]):
            cand = dict(zip(ids, combo))
            k = key(cand)
            if k is not None and (best_key is None or k < best_key):
                best, best_key = cand, k
    else:  # local search for large instances
        improved = True
        while improved:
            improved = False
            for t in T:
                for o in options[t["id"]]:
                    if o == best[t["id"]]:
                        continue
                    cand = dict(best)
                    cand[t["id"]] = o
                    k = key(cand)
                    if k is not None and (best_key is None or k < best_key):
                        best, best_key, improved = cand, k, True
    return best


def evaluate(employees, tasks, assign):
    T = open_tasks(tasks)
    current = {t["id"]: t.get("assignee") for t in T}
    full = _full(assign, T)
    sim = [dict(t, assignee=full[t["id"]]) if t["id"] in full else t for t in tasks]
    a = analyze(employees, sim)
    moves = _moves(employees, T, current, full)
    m = dict(a["summary"], moves=len(moves), hours_moved=round(sum(x["hours"] for x in moves), 1))
    m["score"] = round(m["overloaded"] * 40 + m["delayed_tasks"] * 25 + m["skill_mismatches"] * 20
                       + m["util_std"] + m["moves"] * 4 + m["avg_delay_risk"] * 0.2, 1)
    return {"assignments": full, "moves": moves, "metrics": m,
            "employees": a["employees"], "tasks": a["tasks"],
            "utilization": [{"name": r["name"], "utilization": r["utilization"]} for r in a["employees"]]}


def optimize(employees, tasks):
    T = open_tasks(tasks)
    specs = [
        ("current", "Current Allocation", "No changes. Shows today's risk exposure.", _full({}, T)),
        ("minimum", "Minimum Reallocation", "Fewest and smallest task moves needed to remove overload.", _minimum(employees, tasks)),
        ("balanced", "Balanced Allocation", "Best fit overall: removes skill mismatches and evens out utilization.", _balanced(employees, tasks)),
    ]
    strategies = []
    for key, name, desc, assign in specs:
        s = evaluate(employees, tasks, assign)
        s.update(key=key, name=name, description=desc)
        strategies.append(s)
    # Python (not Gemini) picks the recommendation: lowest composite score, then fewest moves.
    rec = min(strategies, key=lambda s: (s["metrics"]["score"], s["metrics"]["moves"]))["key"]
    return strategies, rec


def auto_assign_employee(employees, tasks, target_id):
    """Automatically select matching open tasks for a newly registered employee.
    Hard rules:
      - target employee must have the required skill
      - target employee's total load must not exceed their capacity
    Returns an evaluated allocation dict with per-task assignment reasons.
    """
    T = open_tasks(tasks)
    emp = {e["id"]: e for e in employees}
    target = emp.get(target_id)
    if not target:
        return None
    assign = _full({}, T)
    load = _loads(employees, T, assign)
    target_cap = max(target["capacity"], 1)
    reasons = {}

    while True:
        candidates = []
        for t in T:
            src_id = assign.get(t["id"]) or ""
            if src_id == target_id:
                continue
            if not has_skill(target, t["skill"]):
                continue
            if load[target_id] + t["hours"] > target["capacity"]:
                continue

            src = emp.get(src_id)
            target_after_util = (load[target_id] + t["hours"]) / target_cap
            if not src:
                tier = 0
                src_util = 999.0
                reason = "Unassigned task matched employee skills"
            else:
                src_util = load[src_id] / max(src["capacity"], 1)
                if not has_skill(src, t["skill"]):
                    tier = 1
                    reason = f"Resolved skill mismatch (moved from {src['name']})"
                elif src_util > 1.0:
                    tier = 2
                    reason = f"Relieved overload on {src['name']} ({round(src_util * 100, 1)}%)"
                elif src_util >= 0.55 and target_after_util < src_util:
                    tier = 3
                    reason = f"Balanced workload from {src['name']} ({round(src_util * 100, 1)}%)"
                else:
                    continue

            rank = (tier, PRIORITY_ORDER.get(t["priority"], 1), t["deadline_days"], -src_util, -t["hours"])
            candidates.append((rank, t, src_id, reason))

        if not candidates:
            break
        candidates.sort(key=lambda item: item[0])
        _, chosen, src_id, reason = candidates[0]
        assign[chosen["id"]] = target_id
        load[target_id] += chosen["hours"]
        if src_id in load:
            load[src_id] -= chosen["hours"]
        reasons[chosen["id"]] = reason

    result = evaluate(employees, tasks, assign)
    for mv in result["moves"]:
        mv["reason"] = reasons.get(mv["task_id"], "")
    result["reasons"] = reasons
    return result
