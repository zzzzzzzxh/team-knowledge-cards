"""Local knowledge-card evaluation. Run with python -B evals/run.py --help."""
import argparse
from fnmatch import fnmatchcase
from pathlib import Path
import subprocess
import sys

from drafts import generate, ROOT
from cases import load_case, validate_refs
from experiment import ARMS, run
from grading import regrade


def model_options(p):
    p.add_argument("--model", required=True, help="A model available to the local Codex CLI")
    p.add_argument("--out", type=Path, required=True, help="New private output directory outside the library")
    p.add_argument("--timeout", type=int, default=600)
    p.add_argument("--effort", choices=("low", "medium", "high"), default="medium")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    p = sub.add_parser("distill", help="Send selected approved text to Codex for a new practice draft")
    p.add_argument("sources", nargs="+", type=Path)
    p.add_argument("--cards-only", action="store_true", help="Only paired cards with supplied dated locators")
    p.add_argument("--focus", default="", help="Optional topic or constraint")
    model_options(p)
    p = sub.add_parser("regrade", help="Check a frozen run and export blind packets, or apply independent ballots")
    p.add_argument("source", type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--case", type=Path, help="An independently reviewed newer rubric")
    p.add_argument("--ballot", type=Path, action="append", default=[])
    p.add_argument("--judge-model", help="Opt in to independent model calls on authorized packets")
    p.add_argument("--timeout", type=int, default=480)
    for mode in ("check", "replay", "rerun"):
        p = sub.add_parser(mode)
        p.add_argument("case", type=Path)
        p.add_argument("--library-root", type=Path, default=ROOT)
        if mode == "check":
            p.add_argument("--changed", action="append", default=[], help="Changed project path, repeatable")
            continue
        p.add_argument("--repo", type=Path, help="Local Git repository containing the historical revision")
        p.add_argument("--snapshot", type=Path, help="Explicit, sanitized task directory")
        p.add_argument("--compare", choices=ARMS, default="cards")
        p.add_argument("--baseline", type=Path)
        p.add_argument("--baseline-model")
        p.add_argument("--card", action="append", help="Remove just this ID in the without arm. Repeatable.")
        p.add_argument("--seed", type=int, default=0, help="Randomize arm order only")
        p.add_argument("--plan-only", action="store_true", help="Check and freeze locally without a model call")
        p.add_argument("--input-review", type=Path,
                       help="Approved input-review template from a matching plan-only run. Omit for debug.")
        if mode == "replay":
            p.add_argument("--backend", choices=("local", "rsim"), default="local")
        model_options(p)
    args = parser.parse_args()
    if getattr(args, "timeout", 1) <= 0:
        raise ValueError("Timeout must be positive")
    if hasattr(args, "out"):
        location = args.out.resolve()
        for base in (ROOT, getattr(args, "source", None), getattr(args, "library_root", None)):
            if base and (location == base.resolve() or base.resolve() in location.parents):
                raise ValueError("Choose a new output directory outside your toolkit, library and run")
    if args.mode == "regrade":
        summary = regrade(args.source, args.out, args.case, args.ballot, args.judge_model, args.timeout)
        print("Quality by arm:", {n: a["quality"] for n, a in summary["arms"].items()})
        if any(any(reason.startswith("invalid record:") for reason in arm["exclusions"])
               for arm in summary["arms"].values()):
            raise ValueError("Invalid records excluded; see the retained summary")
        if args.ballot and (summary["ballot_issues"] or any(
                arm.get("ballot_exclusions") for arm in summary["arms"].values())):
            raise ValueError("Ballot issues recorded; see the retained summary")
    elif args.mode == "check":
        base = args.case
        paths = [base] if base.is_file() or (base/"case.md").exists() else sorted(
            path for path in base.rglob("*.md") if "fixtures" not in path.relative_to(base).parts)
        if not paths:
            raise ValueError("No case documents found")
        ids = set()
        for path in paths:
            case = load_case(path)
            validate_refs(case, args.library_root)
            if case["id"] in ids:
                raise ValueError("Duplicate case ID")
            ids.add(case["id"])
            impacted = any(fnmatchcase(f, glob) for f in args.changed for glob in case.get("dependencies", []))
            print("Checked", case["id"], len(case["knowledge_refs"]), "linked cards. Static checks only.",
                  "Possibly affected. Review behavior." if impacted else "")
    elif args.mode == "distill":
        generate(args.sources, args.out, args.model, args.timeout, args.effort, args.focus, args.cards_only)
        print("Review-only drafts:", args.out/"review")
    else:
        run(args)
        if not args.plan_only:
            summary = regrade(args.out, args.out/"review")
            print("Blind packets and ungraded summary:", args.out/"review")
            if summary["attempts"]["completed"] != summary["attempts"]["planned"]:
                raise ValueError("Incomplete attempts retained in the summary")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        sys.exit(f"Evaluation incomplete: {error}")
