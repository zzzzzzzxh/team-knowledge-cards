"""Bind a human input-separation declaration to a frozen evaluation plan."""
import json

from driver import digest

DECLARATION = (
    "I inspected the exact task prompt, every staged work file, guide, reference, card, "
    "and any inline retrieval for every arm against the grading materials. "
    "I found no grader-only hints or answers, including rewritten, embedded or split content. "
    "My notes record the scope and client boundary. This is a human review, not a filesystem guarantee."
)


def template(plan):
    frozen = {key: value for key, value in plan.items() if key not in {"created", "input_review"}}
    fingerprint = digest(json.dumps(frozen, sort_keys=True, ensure_ascii=False).encode())
    return dict(plan_sha256=fingerprint, declaration=DECLARATION, reviewer="", notes="", approved=False)


def validate(review, plan):
    expected = template(plan)
    if (not isinstance(review, dict) or review.keys() != expected.keys()
            or review["plan_sha256"] != expected["plan_sha256"]
            or review["declaration"] != DECLARATION or review["approved"] is not True
            or any(not isinstance(review[k], str) or not review[k].strip() for k in ("reviewer", "notes"))):
        raise ValueError("An approved human input review bound to this frozen plan is required")
    return review


def read_review(path, plan):
    return validate(json.loads(path.read_bytes()), plan)
