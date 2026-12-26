"""Freeze one comparison and run every arm in a separate, fresh Codex session."""
from datetime import datetime, timezone
import os
from pathlib import Path
import random
import shutil
import subprocess
import tempfile

from cases import load_case, validate_refs
from drafts import ROOT
from driver import ask, digest, write_json
from fixtures import check_solver_manifest, copy_fixture, export_git, grading_text_hashes, manifest, stage_toolkit
from input_review import read_review, template
from replay import prepare, Scenario

ARMS = {
    "cards": ("without", "with"),
    "release": ("native", "tools", "skill"),
    "aa": ("first", "second"),
    "skill": ("baseline", "candidate"),
    "library": ("baseline", "candidate"),
    "model": ("baseline", "candidate"),
}


def setup(case, options, home, arm):
    if arm == "native":
        return None
    if options.compare == "release":
        (home/"advertise").touch()
    if options.compare == "skill" and arm == "baseline":
        kit = options.baseline
    else:
        kit = ROOT
    library = options.baseline if options.compare == "library" and arm == "baseline" else options.library_root
    ids = None
    if arm == "without":
        ids = []
        if options.card:
            all_ids = set(p.name.split(".")[0] for p in (library/"knowledge").rglob("*.md"))
            if not set(options.card) <= all_ids:
                raise ValueError("Unknown card in comparison")
            ids = sorted(all_ids - set(options.card))
    target = home / ("toolkit" if arm == "tools" else ".codex/skills/team-knowledge-cards")
    stage_toolkit(kit, library, target, ids)
    (target/"knowledge").mkdir(exist_ok=True)
    if arm == "tools":
        # No skill discovery or use instructions. Keep brief's data response.
        guide = target/"skills/knowledge-use"
        for p in guide.rglob("*.md"):
            p.write_bytes(b"<!-- brief --><!-- /brief -->")
    return target


def run(options):
    if (options.compare in ("skill", "library")) != bool(options.baseline):
        raise ValueError("Supply --baseline only for skill and library comparisons")
    if (options.compare == "model") != bool(options.baseline_model):
        raise ValueError("Supply --baseline-model only for a model comparison")
    if options.card and options.compare != "cards":
        raise ValueError("--card requires --compare cards")
    case = load_case(options.case)
    if options.repo and not case.get("revision"):
        raise ValueError("A repository-backed test requires a frozen commit. Otherwise supply a snapshot")
    validate_refs(case, options.library_root)
    refs = [v.split("/", 1)[1] for v in case["knowledge_refs"]]
    if options.card and (not set(options.card) <= set(refs) or len(options.card) != len(set(options.card))):
        raise ValueError("Choose distinct IDs referenced by the case")
    scenario = (prepare(case, options.backend) if options.mode == "replay"
                else Scenario(case["prompt"], "full_task", "local", ["snapshot"]))
    prompt = scenario.prompt
    order = list(ARMS[options.compare])
    random.Random(options.seed).shuffle(order)
    out = options.out.resolve()
    source = options.snapshot or options.repo
    if source is None:
        source = (options.case if options.case.is_dir() else options.case.parent)/"fixtures"
        if not source.is_dir():
            raise ValueError("Supply --repo, --snapshot or a case fixtures/ directory")
    if options.snapshot and options.repo:
        raise ValueError("Select a single fixture source")
    if source.resolve() in out.parents:
        raise ValueError("Save results outside the source")
    with tempfile.TemporaryDirectory(prefix="cards-eval-") as temp:
        base = Path(temp).resolve()
        frozen = base/"source"
        if options.repo:
            export_git(source, case["revision"].lower(), frozen)
        else:
            copy_fixture(source, frozen)
        files = manifest(frozen)
        casefile = options.case / "case.md" if options.case.is_dir() else options.case
        grading_hashes = grading_text_hashes(case["rubric"]) | {digest(casefile.read_bytes())}
        check_solver_manifest(files, grading_hashes)
        plan = dict(protocol_version=3, created=datetime.now(timezone.utc).isoformat(),
                    path_case="windows" if os.name == "nt" else "sensitive",
                    mode=options.mode, comparison=options.compare,
                    case=case, files=files, input_type="git" if options.repo else "directory", **scenario._asdict(),
                    seed=options.seed, order=order, arms={}, targets=options.card or refs,
                    effort=options.effort, timeout=options.timeout,
                    harness={p.name: digest(p.read_bytes()) for p in sorted(Path(__file__).parent.glob("*.py"))})
        homes, kits = {}, {}
        for index, name in enumerate(order):
            home = homes[name] = base/f"profile-{index}"
            copy_fixture(frozen, home/"work")
            kits[name] = setup(case, options, home, name)
            model = options.baseline_model if name == "baseline" and options.compare == "model" else options.model
            kit_files = manifest(kits[name]) if kits[name] else {}
            if grading_hashes.intersection(kit_files.values()):
                raise ValueError("Grading material in the answer-side toolkit")
            plan["arms"][name] = dict(kit=kit_files, model=model)
        validate_delta(plan)
        if options.input_review:
            plan["input_review"] = read_review(options.input_review, plan)
        out.mkdir(parents=True, exist_ok=False)
        write_json(out/"plan.json", plan)
        write_json(out/"input-review-template.json", template(plan))
        print("Frozen", case["id"], len(files), "files,", options.mode, order, flush=True)
        if options.plan_only:
            shutil.copytree(frozen, out/"review-inputs/work")
            for name, kit in kits.items():
                if kit:
                    shutil.copytree(kit, out/"review-inputs/kits"/name)
            return
        if not options.input_review:
            print("Debug run: no formal comparison without prior human input review.", flush=True)
        key = digest((out/"plan.json").read_bytes())
        for name in order:
            dest, home, kit = out/name, homes[name], kits[name]
            dest.mkdir()
            arm = plan["arms"][name]
            def verify():
                if manifest(home/"work") != files or (kit and arm["kit"] != manifest(kit)):
                    raise ValueError("Fixture or toolkit changed")
                if digest((out/"plan.json").read_bytes()) != key:
                    raise ValueError("Plan changed")
            status = {"plan": key, "status": "complete"}
            try:
                verify()
                write_json(dest/"started.json", {"plan": key})
                print("Starting", name, flush=True)
                ask(home, prompt, dest, arm["model"], options.timeout, options.effort)
                verify()
                status["receipt"] = digest((dest/"receipt.json").read_bytes())
            except (ValueError, OSError, subprocess.SubprocessError) as exc:
                status["status"] = "incomplete"
                status["reason"] = str(exc)[:350]
            write_json(dest/"status.json", status)
            print(name, status["status"], flush=True)


def validate_delta(plan):
    arms = plan["arms"]
    kind = plan["comparison"]
    if kind == "release":
        stripped = lambda name: {n: h for n, h in arms[name]["kit"].items() if not n.startswith("skills/")}
        if arms["native"]["kit"] or stripped("tools") != stripped("skill"):
            raise ValueError("Release arms do not have matching resources")
        return
    a, b = (arms[n]["kit"] for n in ARMS[kind])
    changes = {k for k in set(a)|set(b) if a.get(k) != b.get(k)}
    allowed = {"skill": "skills/knowledge-use/", "cards": "knowledge/", "library": "knowledge/"}
    if any(not k.startswith(allowed.get(kind, "no-allowed-file/")) for k in changes):
        raise ValueError("Another factor changed across arms")
    if not changes and kind in allowed:
        raise ValueError("Selected comparison does not change any input file")
    if kind == "cards":
        changed_ids = {Path(n).stem.removesuffix(".zh-CN") for n in changes}
        if not (set(plan["targets"]) <= changed_ids and set(a) <= set(b)
                and all(a[n] == b[n] for n in a) and len(changes) == 2 * len(changed_ids)):
            raise ValueError("The card comparison did not add the expected bilingual pairs")
        if any(k.startswith("knowledge/") for k in a) and set(plan["targets"]) != changed_ids:
            raise ValueError("Unrelated cards changed")
