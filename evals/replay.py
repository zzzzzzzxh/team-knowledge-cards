"""The local reconstruction boundary. Never treat ordinary logs as wire recordings."""
from typing import NamedTuple


class Scenario(NamedTuple):
    prompt: str
    scope: str
    backend: str
    fixed_inputs: list[str]


def prepare(case, backend):
    """Only answering inputs cross this boundary. No rubric or target knowledge IDs."""
    if backend == "rsim":
        raise ValueError("rsim adapter reserved. Native recording and request replay are unavailable")
    if backend != "local" or not case["prefix"]:
        raise ValueError("Local reconstruction needs a non-empty pre-decision context")
    prompt = case["prefix"] + "\n\n" + case["prompt"]
    return Scenario(prompt, "reconstructed_decision", backend, ["snapshot", "prior_context"])
