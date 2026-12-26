"""Offline acceptance of the bundled sample library. Never reads user libraries."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent


def main():
    with tempfile.TemporaryDirectory() as temp:
        def cli(*args, reject=False):
            p = subprocess.run([sys.executable, "-IB", "-X", "utf8", ROOT/"tools/knowledge.py",
                                "--config", Path(temp)/"none", *args], cwd=ROOT, capture_output=True,
                               encoding="utf8", timeout=30)
            if (p.returncode == 0) == reject or "Traceback" in p.stderr:
                raise ValueError(" ".join(args) + " " + p.stderr[:300])
            return p.stdout

        print(cli("check", "--review", "--grounded").strip())
        for query, key, lang in (
            ("executable_paths Python", "avoid-overriding-task-python", "en"),
            ("testbed conda", "separate-swe-task-and-tool-runtimes", "zh"),
            ("任务镜像 image_map", "resolve-sidecar-task-image", "zh"),
            ("sidecar glibc payload", "verify-sidecar-payload", "en"),
        ):
            raw = cli("brief", query, "--lang", lang, "--limit", "2")
            rows = json.loads(raw.splitlines()[-1]) if raw else []
            card = next((r for r in rows if r["id"] == key), None)
            if not card or card["state"] != "traceable" or not card["evidence"]:
                raise ValueError("Missing result or citation for " + query)
            print(query, "=>", card["citation"], "|", card["scope"], "|", card["evidence"][0]["locator"])
        cli("open", "resolve-sidecar-task-image", "--library", "public", "--as-of", "2026-11-30", reject=True)
        cli("open", "avoid-overriding-task-python", "--library", "public",
            "--fact", "configuration=unrelated", reject=True)
        cli("open", "avoid-overriding-task-python", "--library", "nonexistent", reject=True)
        if cli("brief", "zzunmatchedprobezz"):
            raise ValueError("Unexpected fallback")
        print("OK | cutoff, incompatible target, unknown library, empty result")
        print("Offline fixtures only. No model, network, installation or task execution.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as err:
        sys.exit(f"Check the trial package: {err}")
