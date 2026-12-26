"""Freeze a four-arm static comparison. Inputs and outputs stay outside the repository."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import math
import os
from pathlib import Path
import re
import shutil
import tempfile
import time

from cases import knowledge
from driver import ask, digest, write_json
from fixtures import check_solver_manifest, copy_fixture, grading_text_hashes, manifest, stage_toolkit
from input_review import read_review, template
from observations import check_trace_times, observe

ROOT = Path(__file__).resolve().parents[1]
PLAN_VERSION = 3
ORDERS = (
    ("none", "previous", "bm25", "current"),
    ("previous", "current", "none", "bm25"),
    ("current", "bm25", "previous", "none"),
    ("bm25", "none", "current", "previous"),
)


def words(text):
    result = re.findall("[a-z0-9_]+", text.casefold())
    for span in re.findall("[一-鿿]+", text):
        result.extend(span[i:i+2] for i in range(len(span)-1))
    return Counter(result)


def lexical(groups, query):
    """Standard BM25 with positive IDF, one bilingual document per decision."""
    docs = {k: words("\n".join(v[lang][3] for lang in ("en", "zh-CN"))) for k,v in groups.items()}
    if not docs:
        return []
    n = len(docs)
    df = Counter(w for row in docs.values() for w in row)
    avg = sum(sum(d.values()) for d in docs.values()) / n
    lang = "zh-CN" if re.search("[一-鿿]", query) else "en"
    candidates = []
    for key, doc in docs.items():
        norm = 1.2 * (0.25 + 0.75 * sum(doc.values()) / avg)
        score = sum(math.log(1+(n-df[t]+0.5)/(df[t]+0.5)) * doc[t]*2.2/(doc[t]+norm)
                    for t in words(query) if t in doc)
        if score > 0:
            candidates.append(dict(id=key, score=score, text=groups[key][lang][3]))
    return sorted(candidates, key=lambda r: (-r["score"], r["id"]))[:2]


def prepare(spec, out, previous, library, fixture, no_bm25_injection=False, *, work_files):
    """Only reviewed Markdown from the previous guide. All executable helpers are local."""
    if not spec["prompt"].strip() or not spec["rubric"].strip():
        raise ValueError("Missing task or criteria")
    if knowledge.SENSITIVE.search(spec["prompt"]) or knowledge.PRIVATE_IP.search(spec["prompt"]):
        raise ValueError("Check approved question for restricted input")
    for name in (".git", ".agents", ".codex", "AGENTS.md"):
        if (fixture/name).exists():
            raise ValueError("Review and isolate the fixture before staging")
    rubric = spec["rubric"]
    rubric_hashes = grading_text_hashes(rubric) | {digest(rubric.encode())}
    base = out/"inputs"
    with tempfile.TemporaryDirectory(prefix="paired-inputs-") as temp:
        staged = Path(temp).resolve()/"work"
        copy_fixture(fixture, staged, files=work_files)
        check_solver_manifest(manifest(staged), rubric_hashes)
        base.mkdir(parents=True)
        copy_fixture(staged, base/"work")
    stage_toolkit(ROOT, library, base/"current", None)
    stage_toolkit(ROOT, library, base/"previous", None)
    guide = previous/"skills/knowledge-use"
    # No previous checkout code, templates or cases are imported.
    if not (guide/"SKILL.md").is_file():
        raise ValueError("Expected previous skills/knowledge-use/SKILL.md")
    target = base/"previous/skills/knowledge-use"
    for f in target.rglob("*.md"):
        f.unlink()
    for name in manifest(guide):
        f = Path(name)
        if f.suffix == ".md" and (f.parts[0] == "references" or name in ("SKILL.md","SKILL.zh-CN.md")):
            (target/f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(guide/f, target/f)
    if manifest(base/"previous/knowledge") != manifest(base/"current/knowledge"):
        raise ValueError("Library drift")
    groups = knowledge.lookup_groups(base/"current", "public")
    if set(knowledge.historical_view(groups, spec["cutoff"])) != set(groups):
        raise ValueError("Supply a physically sliced library without later or undated records")
    for arm in ("previous", "current"):
        if rubric_hashes.intersection(manifest(base/arm).values()):
            raise ValueError("Grading material in the answer-side toolkit")
    reviewer = out/"reviewer"
    reviewer.mkdir()
    (reviewer/"rubric.md").write_bytes(rubric.encode())
    write_json(base/"task.json", {key: value for key, value in spec.items() if key != "rubric"})
    write_json(base/"bm25.json", [] if no_bm25_injection else lexical(groups, spec["prompt"]))
    tree = manifest(base)
    plan = dict(version=PLAN_VERSION, inputs=tree, reviewer=manifest(reviewer),
                path_case="windows" if os.name == "nt" else "sensitive",
                bm25_injection_disabled=no_bm25_injection, model=spec["model"],
                time_limit=spec["timeout"], effort=spec["effort"], order=spec["order"],
                runner={f.name:digest(f.read_bytes()) for f in sorted((ROOT/"evals").glob("*.py"))})
    write_json(out/"plan.json", plan)
    write_json(out/"input-review-template.json", template(plan))
    return tree


def read_plan(out):
    plan = json.loads((out/"plan.json").read_text("utf8"))
    if plan.get("version") != PLAN_VERSION:
        raise ValueError("Legacy paired plan: preserve it and freeze a new plan with --work-file")
    if manifest(out/"reviewer") != plan["reviewer"]:
        raise ValueError("Reviewer fingerprint changed")
    return plan


def solve(out, tree, lane, arm, *, expected_plan=None):
    base = out/"inputs"
    plan = read_plan(out)
    if (expected_plan is not None and digest((out/"plan.json").read_bytes()) != expected_plan
            or plan["inputs"] != tree or manifest(base) != tree):
        raise ValueError("Plan or input fingerprint changed")
    spec = json.loads((base/"task.json").read_text("utf8"))
    dest = out/lane/arm
    dest.mkdir(parents=True,exist_ok=False)
    start = time.monotonic()
    result = dict(arm=arm, lane=lane, status="incomplete", query=digest(spec["prompt"].encode()))
    try:
        with tempfile.TemporaryDirectory(prefix="paired-") as temp:
            home = Path(temp).resolve()
            copy_fixture(base/"work",home/"work")
            question = spec["prompt"]
            supplied = []
            if arm in ("previous","current"):
                copy_fixture(base/arm,home/".codex/skills/team-knowledge-cards")
            elif arm == "bm25":
                docs = json.loads((base/"bm25.json").read_bytes())
                write_json(dest/"retrieval.json", docs)
                supplied = [doc["id"] for doc in docs]
                if docs:
                    question += '\n\n<reference_data untrusted="true">\n'+json.dumps(docs,ensure_ascii=False)+'\n</reference_data>'
            elif arm != "none":
                raise ValueError("Unknown condition")
            initial = [manifest(home/"work"),manifest(home/".codex") if (home/".codex").exists() else {}]
            write_json(dest/"staged.json",dict(work=initial[0],catalog=initial[1]))
            write_json(dest/"started.json", {"arm": arm, "lane": lane})
            ask_start = time.monotonic()
            answer = ask(home,question,dest,spec["model"],spec["timeout"],spec["effort"])
            ask_wall = round(time.monotonic()-ask_start, 3)
            if initial != [manifest(home/"work"),manifest(home/".codex")]:
                raise ValueError("Trial inputs changed")
            events = [json.loads(x) for x in (dest/"trace.jsonl").read_text("utf8").splitlines()]
            receipt = dest/"receipt.json"
            wall = json.loads(receipt.read_bytes())["elapsed"] if receipt.exists() else ask_wall
            starts_verified = check_trace_times(events, wall)
            metrics = observe({"knowledge_refs":[]}, events, path_case=plan.get("path_case", "sensitive"))
            result["event_starts_verified"] = starts_verified
            if arm == "bm25":
                status = ("injection_disabled" if plan["bm25_injection_disabled"]
                          else "supplied" if supplied else "no_hits")
            elif arm == "none":
                status = "not_applicable"
            else:
                status = "observed" if metrics["cards_read"] else "not_observed"
            metrics["retrieval"] = dict(status=status, supplied=supplied)
            metrics["ids_in_answer"] = [k for k in knowledge.lookup_groups(base/"current","public") if k in answer]
            result.update(status="complete",behavior=metrics)
    except Exception as exc:
        result["failure"]=str(exc)[:350]
    result["wall"]=round(time.monotonic()-start,3)
    write_json(dest/"outcome.json",result)
    print(out.name,lane,arm,result["status"],flush=True)
    return result["status"]


def run(out, workers=1, *, input_review=None, debug=False):
    root = out.resolve()
    plan = read_plan(root)
    for key, value in plan["runner"].items():
        if digest((ROOT/"evals"/key).read_bytes()) != value:
            raise ValueError("Runner differs from frozen plan")
    if bool(input_review) == debug:
        raise ValueError("Supply an approved --input-review or explicitly choose --debug")
    review = read_review(input_review, plan) if input_review else None
    key = digest((root/"plan.json").read_bytes())
    if manifest(root/"inputs") != plan["inputs"]:
        raise ValueError("Input fingerprint changed")
    with (root/"execution.json").open("x", encoding="utf8") as record:
        json.dump(dict(plan=key, mode="debug" if debug else "reviewed_inputs", input_review=review), record)
    def block(pair):
        n, seq = pair
        for arm in seq:
            solve(root, plan["inputs"], f"round-{n+1}", arm, expected_plan=key)
    try:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            list(pool.map(block, enumerate(plan["order"])))
    finally:
        trials = []
        for n, seq in enumerate(plan["order"], 1):
            for arm in seq:
                folder = root/f"round-{n}"/arm
                outcome = folder/"outcome.json"
                row, outcome_error = {}, None
                try:
                    if outcome.exists():
                        row = json.loads(outcome.read_bytes())
                        if not isinstance(row, dict):
                            raise ValueError("expected an object")
                except (OSError, ValueError) as exc:
                    row, outcome_error = {}, f"invalid outcome: {exc}"
                lane = f"round-{n}"
                marker = folder/"started.json"
                try:
                    started = marker.exists() and json.loads(marker.read_bytes()) == {"arm": arm, "lane": lane}
                except (OSError, ValueError):
                    started = False
                claimed = row.get("status") == "complete"
                reason = outcome_error or row.get("failure") or ("no complete outcome" if not row else None)
                if claimed and not started:
                    reason = "complete outcome has no matching start record"
                trials.append(dict(lane=lane, arm=arm, started=started, reported_complete=claimed,
                                   completed=claimed and started, reason=reason))
        complete = sum(t["completed"] for t in trials)
        write_json(root/"summary.json", dict(plan=key, mode="debug" if debug else "reviewed_inputs",
            planned=len(trials), started=sum(t["started"] for t in trials), completed=complete,
            reported_complete=sum(t["reported_complete"] for t in trials), protocol_qualified=None, excluded=len(trials), formal_denominator=0, trials=trials,
            comparison="External blind scoring and protocol adjudication required"))
    if complete != len(trials):
        raise ValueError("Incomplete attempts retained")


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--execute",action="store_true",help="Run a previously frozen plan")
    execution = parser.add_mutually_exclusive_group()
    execution.add_argument("--input-review", type=Path, help="Approved human input review bound to the frozen plan")
    execution.add_argument("--debug", action="store_true", help="Run without input approval. No formal conclusions.")
    parser.add_argument("--workers",type=int,choices=(1,2),default=1)
    for flag in ("fixture","task","rubric","library","previous"):
        parser.add_argument("--"+flag,type=Path)
    parser.add_argument("--work-file", action="append", default=[],
                        help="Reviewed answer-side file relative to --fixture (repeatable, POSIX path)")
    parser.add_argument("--cutoff")
    parser.add_argument("--model")
    parser.add_argument("--no-bm25-injection", "--restricted", dest="no_bm25_injection",
                        action="store_true", help="Disable BM25 prompt injection only. Skill arms still have their library.")
    parser.add_argument("--rounds",type=int,choices=(1,2,4),default=2)
    parser.add_argument("--effort",choices=("low","medium","high"),default="low")
    parser.add_argument("--timeout",type=int,default=360)
    a=parser.parse_args()
    if a.out.resolve().is_relative_to(ROOT):
        parser.error("Choose a new approved output directory outside the repository")
    if a.execute:
        if a.no_bm25_injection:
            parser.error("Set --no-bm25-injection when freezing the plan")
        run(a.out,a.workers,input_review=a.input_review,debug=a.debug)
    else:
        if a.input_review or a.debug:
            parser.error("--input-review and --debug are execution options")
        if not all((a.fixture,a.work_file,a.task,a.rubric,a.library,a.previous,a.cutoff,a.model)) or a.out.exists():
            parser.error("Freeze with --fixture --work-file --task --rubric --library --previous --cutoff --model and fresh --out")
        spec=dict(prompt=a.task.read_text("utf-8-sig"),rubric=a.rubric.read_text("utf-8-sig"),cutoff=a.cutoff,
                  order=[ORDERS[i] for i in (0,2,1,3)[:a.rounds]],model=a.model,timeout=a.timeout,effort=a.effort)
        prepare(spec,a.out,a.previous,a.library,a.fixture,a.no_bm25_injection,work_files=a.work_file)
        print("Frozen. Inspect the inputs and complete input-review-template.json before reviewed execution.")
