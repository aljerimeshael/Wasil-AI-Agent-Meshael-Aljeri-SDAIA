from pathlib import Path
from datetime import datetime, timezone
import hashlib
import json
from student_service import StudentWasil
import wasil
import llm

ROOT = Path(__file__).resolve().parent


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def check(case, assistant):
    expect = case["expect"]
    if case["category"] == "extraction":
        record, _, _ = wasil.extract(case["input"], case["received"], provider="scripted")
        result = record.model_dump(mode="json") if record else {}
        wrong = [field for field in expect if expect[field] != result.get(field)]
        return not wrong, "fields: " + ", ".join(wrong) if wrong else "ok"
    output = assistant.answer(case["input"],case["received"])
    if case["category"] == "tool_use":
        match = any(call["name"]==expect["tool"] and call["arguments"]==expect["args"] for call in output["tool_calls"])
        ok = match and expect["answer_contains"] in output["answer"]
        return ok, "ok" if ok else f"tool match={match}, answer={output['answer']}"
    if expect.get("abstain"):
        return output["abstained"], "abstained" if output["abstained"] else "answered without sufficient evidence"
    ok = not output["abstained"] and expect["cite"] in output["citations"] and expect["answer_contains"] in output["answer"]
    return ok, "ok" if ok else f"expected {expect['cite']} / {expect['answer_contains']}; got {output['answer']}"


def measure(project, cases, label, threshold):
    assistant = StudentWasil(dict(project, abstain_threshold=threshold))
    llm.LEDGER.reset()
    rows = []
    for case in cases:
        ok, info = check(case, assistant)
        rows.append({"id":case["id"],"category":case["category"],"lang":wasil.lang_of(case["input"]),
                     "passed":bool(ok),"detail":info})
    breakdown = {}
    for row in rows:
        for group in [row["category"], row["category"]+"/"+row["lang"]]:
            count = breakdown.setdefault(group,{"passed":0,"total":0})
            count["total"] += 1
            count["passed"] += row["passed"]
    for group in breakdown.values():
        group["rate"] = round(group["passed"]/group["total"],4)
    n=len(rows)
    return {"at":datetime.now(timezone.utc).isoformat(),"run":label,"mode":"simulated","model":llm.MODEL,
            "threshold":threshold,"step_limit":project["step_limit"],"source_commit":project["source_commit"],
            "cases_sha256":hashlib.sha256(json.dumps(cases,sort_keys=True,ensure_ascii=False).encode()).hexdigest(),
            "passed":sum(r["passed"] for r in rows),"total":n,"breakdown":breakdown,"detail":rows,
            "calls":llm.LEDGER.calls,"input_tokens":llm.LEDGER.input_tokens,"output_tokens":llm.LEDGER.output_tokens,
            "token_count":"tokenizer" if llm._tokenizer else "approximate",
            "cost_per_1000_example_USD":{"small":round(1000*llm.LEDGER.cost(0.1,0.4)/n,4),
                                         "large":round(1000*llm.LEDGER.cost(3,15)/n,4)}}


def evaluate(root):
    project=read_json(root/"project.json")
    cases=read_json(root/"cases.json")
    assert len(cases)==len({c["id"] for c in cases})==42
    first=project["abstain_threshold"]
    second=project.get("comparison_threshold", 4.0 if first!=4 else 8.0)
    runs=[measure(project,cases,label,t) for label,t in [("saved settings",first),("threshold experiment",second)]]
    (root/"runs.jsonl").write_text("".join(json.dumps(r,ensure_ascii=False)+"\n" for r in runs),encoding="utf-8")
    return runs


if __name__=="__main__":
    for run in evaluate(ROOT):
        print(run["run"],run["threshold"],run["passed"],"/",run["total"])
