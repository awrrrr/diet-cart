"""Compare prompt versions for rule extraction on evaluation/cases.json (one pinned model, temperature 0).

P1 zero-shot | P2 role + constraints | P3 = P2 + 3 examples | P4 = P3 + enforced JSON schema (what the app uses)
P5 = P4 + step-by-step reasoning (trial). P1-P3 ask for JSON in the prompt text only.
Every answer is saved in responses.jsonl, so an interrupted run continues where it stopped.

  python evaluation/run_eval.py          call the model for missing answers, then score
  python evaluation/run_eval.py --score  score the saved answers only"""
import json, os, re, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from langchain.chat_models import init_chat_model  # noqa: E402
from pydantic import Field, ValidationError, create_model  # noqa: E402

from core.extraction import _collapse  # noqa: E402
from core.models import Constraints, HardRule  # noqa: E402
from core.prompts import load_prompt_text  # noqa: E402

MODEL = os.getenv("EVAL_MODEL", "google_genai:gemini-3.5-flash-lite")
RUNS = {"P1": 1, "P2": 1, "P3": 1, "P4": 3, "P5": 1}   # P4 is repeated to measure consistency
PAUSE_S = 4.5
OUT = HERE / "responses.jsonl"
USER = "Document excerpt:\n\"\"\"\n{chunk}\n\"\"\"\nTranscribe its dietary instructions into the schema."   # as in core/extraction.py


def prompt_versions() -> dict[str, str]:
    app = load_prompt_text("extraction.md")
    shape = (HERE / "prompts" / "output_format.md").read_text(encoding="utf-8")
    before_examples = app.split("# Examples")[0].strip()
    return {"P1": (HERE / "prompts" / "p1_zero_shot.md").read_text(encoding="utf-8").strip() + "\n\n" + shape,
            "P2": before_examples + "\n\n" + shape,
            "P3": app.strip() + "\n\n" + shape,
            "P4": app,
            "P5": app.strip() + "\n\n" + (HERE / "prompts" / "p5_reasoning.md").read_text(encoding="utf-8")}


Reasoned = create_model("ReasonedConstraints", reasoning=(str, Field(description="Step-by-step reading of the document")),
                        **{k: (f.annotation, f.default) for k, f in Constraints.model_fields.items()})


def call(version: str, system: str, text: str) -> dict:
    llm = init_chat_model(MODEL, temperature=0, timeout=60, max_retries=0)
    msgs = [("system", system), ("human", USER.replace("{chunk}", text))]
    t = time.time()
    if version in ("P4", "P5"):
        schema = Constraints if version == "P4" else Reasoned
        raw = llm.with_structured_output(schema, include_raw=True).invoke(msgs)["raw"]
        answer = json.dumps(raw.tool_calls[0]["args"], ensure_ascii=False) if raw.tool_calls else raw.text
    else:
        raw = llm.invoke(msgs)
        answer = raw.text
    return dict(answer=answer, seconds=round(time.time() - t, 2), tokens=(raw.usage_metadata or {}).get("total_tokens"))


def collect():
    cases, prompts = json.loads((HERE / "cases.json").read_text()), prompt_versions()
    done = {(r["version"], r["case"], r["run"]) for r in map(json.loads, OUT.read_text().splitlines())} if OUT.exists() else set()
    for run in (1, 2, 3):
        for c in cases:
            for v in prompts:
                if run > RUNS[v] or (v, c["id"], run) in done:
                    continue
                for attempt in range(25):
                    try:
                        r = call(v, prompts[v], c["text"])
                        break
                    except Exception as e:
                        print(v, c["id"], "attempt", attempt + 1, type(e).__name__, str(e)[:160], flush=True)
                        time.sleep(5 if "503" in str(e) else 20)
                else:
                    sys.exit("stopped: run again later to continue")
                with OUT.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(dict(version=v, case=c["id"], run=run, model=MODEL, **r), ensure_ascii=False) + "\n")
                time.sleep(PAUSE_S)


# ---------------------------------------------------------------- scoring (code only, no model)
def norm(s: str) -> str:
    """Lower case, no hyphens or underscores, singular words: 'Fruit juices' and 'fruit_juice' are the same item."""
    words = re.sub(r"[_\-/]+", " ", s.lower()).split()
    return " ".join(w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in words)


def parse(answer: str):
    """(valid hard rules, calorie target, format ok). A ```json fence is accepted; any other extra text is not."""
    s = re.sub(r"^```(?:json)?\s*|\s*```$", "", answer.strip())
    try:
        d = json.loads(s)
        assert isinstance(d, dict)
    except (ValueError, AssertionError):
        return [], None, False
    rules, ok = [], True
    for r in d.get("hard") or []:
        try:
            rules.append(HardRule.model_validate(r))
        except ValidationError:
            ok = False
    try:
        Constraints.model_validate({k: d.get(k) or Constraints.model_fields[k].default for k in ("soft", "notes", "kcal_target_from_report")})
    except ValidationError:
        ok = False
    k = d.get("kcal_target_from_report")
    return rules, k if isinstance(k, (int, float)) and k else None, ok


def score(case: dict, answer: str) -> dict:
    rules, kcal, ok = parse(answer)
    facts = []                                  # every distinct statement the answer makes
    for r in rules:
        if r.kind == "exclude":
            facts += [("ex", norm(i)) for i in r.items]
        elif r.nutrient == "kcal" and r.scope == "day":
            facts.append(("kcal", r.value))
        else:
            facts.append(("lim", r.nutrient, r.op, r.value, r.scope))
    if kcal:
        facts.append(("kcal", float(kcal)))
    facts = list(dict.fromkeys(facts))
    want = [("ex", {norm(a) for a in e}) for e in case["exclude"]] + [("lim", *x) for x in case["limits"]]
    want += [("kcal", case["kcal"])] if case["kcal"] else []
    allowed = {norm(a) for a in case["allowed"]}

    def match(f, w):
        if f[0] != w[0]:
            return False
        if f[0] == "ex":
            return f[1] in w[1]
        if f[0] == "kcal":
            return f[1] == w[1]
        return f[1:3] == w[1:3] and f[4] == w[4] and abs(f[3] - w[3]) <= 0.05 * w[3]
    found = [any(match(f, w) for f in facts) for w in want]
    wrong = [f for f in facts if not any(match(f, w) for w in want) and not (f[0] == "ex" and f[1] in allowed)]
    text = _collapse(case["text"])
    return dict(expected=len(want), found=sum(found), stated=len(facts), unsupported=len(wrong), wrong=wrong,
                missed=[str(w) for w, x in zip(want, found) if not x], correct=ok and all(found) and not wrong, format_ok=ok,
                rules=len(rules), quoted=sum(bool(r.source_quote.strip()) and _collapse(r.source_quote) in text for r in rules),
                key=sorted(map(str, facts)))


def report():
    cases = {c["id"]: c for c in json.loads((HERE / "cases.json").read_text())}
    rows = [json.loads(x) for x in OUT.read_text().splitlines()]
    for r in rows:
        r.update(score(cases[r["case"]], r["answer"]))
    pct = lambda a, b: round(100 * a / b, 1) if b else None  # noqa: E731
    summary = {}
    for v in RUNS:
        x = [r for r in rows if r["version"] == v and r["run"] == 1]
        if not x:
            continue
        total = lambda k: sum(r[k] for r in x)  # noqa: E731
        summary[v] = dict(
            n=len(x), accuracy=pct(total("correct"), len(x)), rules_found=pct(total("found"), total("expected")),
            unsupported=pct(total("unsupported"), total("stated")), format=pct(total("format_ok"), len(x)),
            quotes=pct(total("quoted"), total("rules")), tokens=round(total("tokens") / len(x)),
            median_s=sorted(r["seconds"] for r in x)[len(x) // 2],
            by_kind={k: f"{sum(r['correct'] for r in x if cases[r['case']]['kind'] == k)}/{sum(cases[r['case']]['kind'] == k for r in x)}"
                     for k in ("normal", "difficult", "out_of_scope")},
            counts={k: total(k) for k in ("correct", "expected", "found", "stated", "unsupported", "format_ok", "rules", "quoted")})
    reps = [[r for r in rows if r["version"] == "P4" and r["case"] == c] for c in cases]
    reps = [g for g in reps if len(g) == RUNS["P4"]]
    summary["P4_consistency"] = dict(cases=len(reps), identical=sum(len({str(r["key"]) for r in g}) == 1 for g in reps),
                                     correct_per_run=[sum(r["correct"] for r in rows if r["version"] == "P4" and r["run"] == n) for n in (1, 2, 3)])
    failures = [dict(version=r["version"], case=r["case"], run=r["run"], missed=r["missed"], unsupported=[str(w) for w in r["wrong"]], format_ok=r["format_ok"])
                for r in rows if not r["correct"]]
    (HERE / "results.json").write_text(json.dumps(dict(model=MODEL, summary=summary, failures=failures), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=1))
    for f in failures:
        print(f["version"], f["case"], "run", f["run"], "| missed", f["missed"], "| unsupported", f["unsupported"], "" if f["format_ok"] else "| BAD FORMAT")


if __name__ == "__main__":
    if "--score" not in sys.argv:
        collect()
    report()
