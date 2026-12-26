"""Check the reviewed example pairs against the ledger and optionally an existing local Git object store."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys

import knowledge

ROOT = Path(__file__).resolve().parents[1]


def spans(ledger):
    rows = set()
    for row in ledger.splitlines():
        if not row.startswith("| ") or row.startswith("| ID "):
            continue
        parts = row.strip("|").strip().split(" | ")
        if len(parts) != 4 or not re.fullmatch("[0-9a-f]{64}", parts[3]):
            raise ValueError("Malformed example ledger")
        key = tuple(parts[:3])
        if key in rows:
            raise ValueError("Duplicate source")
        rows.add(key)
        yield key, parts[3]


def verify(repo=None):
    groups = knowledge.lookup_groups(ROOT, "public")
    expected = dict(spans((ROOT/"docs/source-digests.md").read_text("utf8")))
    if not expected:
        raise ValueError("Missing sample ledger")
    actual = set()
    for key in {x[0] for x in expected}:
        if key not in groups:
            raise ValueError("Referenced sample missing")
        for src in knowledge.provenance(groups[key]["en"][3])[0]:
            actual.add((key,src["date"],src["locator"]))
    if actual != set(expected):
        raise ValueError("Source pairs differ from the reviewed sample ledger")
    if repo is not None:
        if not (repo/".git").exists() or repo.resolve().as_posix().startswith("//"):
            raise ValueError("Expected a local repository")
        env={k:v for k,v in os.environ.items() if not k.upper().startswith("GIT_")}
        env.update(GIT_CONFIG_NOSYSTEM="1",GIT_CONFIG_GLOBAL=os.devnull,
                   GIT_ALLOW_PROTOCOL="",GIT_TERMINAL_PROMPT="0")
        for (_,_,ref),signature in expected.items():
            match = re.fullmatch(r"verl-project/uni-agent@([0-9a-f]{40}):([\w./-]+)#L(\d+)-L(\d+)",ref)
            if not match:
                raise ValueError("Unexpected locator")
            sha, name, start, end = match.groups()
            result = subprocess.run(["git","--no-lazy-fetch","--no-replace-objects",
                                     "-C",repo,"cat-file","blob",sha+":"+name],
                                    capture_output=True,env=env,timeout=25)
            if result.returncode:
                raise ValueError(f"Missing local object for {ref}")
            rows=result.stdout.splitlines(keepends=True)
            if int(end)>len(rows) or hashlib.sha256(b"".join(rows[int(start)-1:int(end)])).hexdigest()!=signature:
                raise ValueError(f"Source span mismatch for {ref}")
    print(f"{len(expected)} locators match. " +
          ("Git line digests verified." if repo else "Source bytes not checked."))


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path, nargs="?")
    try:
        verify(parser.parse_args().repo)
    except (ValueError,OSError,subprocess.SubprocessError) as error:
        sys.exit(str(error))
