"""Gemini only EXPLAINS results that Python already computed. Falls back to a template if unavailable."""
import json, os
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

SYSTEM = (
    "You are the explanation layer of WorkBalance, a workforce optimization tool. "
    "Python already calculated every risk score and every allocation. You must ONLY explain the provided data. "
    "Never invent employees, tasks, hours or assignments, and never suggest assignments that are not in the data. "
    "Risk scores are rule-based indicators, not trained burnout or delay predictions. "
    "Strategy numbers are PROJECTED, not actual results. The final decision belongs to the manager. "
    "Reply with JSON only: {\"summary\": str, \"problems\": [str], \"comparison\": [{\"strategy\": str, \"assessment\": str}], "
    "\"recommendation\": str, \"caveats\": [str], \"recommended_strategy\": str}. "
    "recommended_strategy must equal python_recommended in the data."
)


def configured():
    k = os.getenv("GEMINI_API_KEY", "").strip()
    return bool(k) and not k.lower().startswith("your")


def build_context(analysis, strategies, rec):
    return {
        "python_recommended": rec,
        "current_summary": analysis["summary"],
        "employees": [{k: r[k] for k in ("name", "assigned_hours", "capacity", "utilization", "risk_level", "status")} for r in analysis["employees"]],
        "at_risk_tasks": [{k: r[k] for k in ("name", "assignee_name", "est_days", "deadline_days", "delay_level", "status", "skill_match")}
                          for r in analysis["tasks"] if r["delay_level"] != "Low" or not r["skill_match"]],
        "strategies": [{"key": s["key"], "name": s["name"], "projected_metrics": s["metrics"],
                        "moves": [f"{m['task']} ({m['hours']}h): {m['from_name']} -> {m['to_name']}" for m in s["moves"]]}
                       for s in strategies],
    }


def fallback(ctx, reason):
    cur = ctx["current_summary"]
    rec = next(s for s in ctx["strategies"] if s["key"] == ctx["python_recommended"])
    problems = []
    for e in ctx["employees"]:
        if e["utilization"] > 100:
            problems.append(f"{e['name']} is overloaded: {e['assigned_hours']}h assigned vs {e['capacity']}h capacity ({e['utilization']}%).")
        elif e["utilization"] < 60:
            problems.append(f"{e['name']} is underutilized at {e['utilization']}% and has spare capacity.")
    for t in ctx["at_risk_tasks"]:
        if not t["skill_match"]:
            problems.append(f"'{t['name']}' is assigned to {t['assignee_name']}, who lacks the required skill.")
        if t["status"] == "Likely delayed":
            problems.append(f"'{t['name']}' is likely delayed: estimated {t['est_days']} days vs a {t['deadline_days']}-day deadline.")
    comparison = []
    for s in ctx["strategies"]:
        m = s["projected_metrics"]
        comparison.append({"strategy": s["name"], "assessment":
            f"Projected: {m['overloaded']} overloaded, {m['delayed_tasks']} likely-delayed tasks, {m['skill_mismatches']} skill mismatches, "
            f"max utilization {m['max_utilization']}%, {m['moves']} task move(s)."})
    moves = "; ".join(rec["moves"]) or "no task moves"
    return {
        "summary": f"{cur['overloaded']} employee(s) overloaded, {cur['delayed_tasks']} task(s) likely delayed and {cur['skill_mismatches']} skill mismatch(es) in the current allocation.",
        "problems": problems or ["No major workload problems detected."],
        "comparison": comparison,
        "recommendation": f"The optimizer recommends '{rec['name']}' ({moves}) because it has the lowest composite score "
                          f"({rec['projected_metrics']['score']}) among the strategies it evaluated.",
        "caveats": ["Risk scores are rule-based indicators, not trained predictions.",
                    "All improvements shown are projected until a manager approves and assignments are updated.",
                    f"Template explanation used ({reason})."],
        "recommended_strategy": ctx["python_recommended"],
    }


def explain(analysis, strategies, rec):
    ctx = build_context(analysis, strategies, rec)
    if not configured():
        return fallback(ctx, "Gemini API key not configured"), "fallback"
    model = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    body = {"systemInstruction": {"parts": [{"text": SYSTEM}]},
            "contents": [{"role": "user", "parts": [{"text": "Explain these calculated results:\n" + json.dumps(ctx)}]}],
            "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"}}
    try:
        import httpx
        r = httpx.post(url, json=body, headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"].strip()}, timeout=30)
        r.raise_for_status()
        out = json.loads(r.json()["candidates"][0]["content"]["parts"][0]["text"])
        need = {"summary", "problems", "comparison", "recommendation", "caveats"}
        if not need <= set(out) or out.get("recommended_strategy") != rec:
            return fallback(ctx, "Gemini response failed validation"), "fallback"
        return out, "gemini"
    except Exception as ex:  # network, quota, parsing ...
        return fallback(ctx, f"Gemini unavailable: {type(ex).__name__}"), "fallback"
