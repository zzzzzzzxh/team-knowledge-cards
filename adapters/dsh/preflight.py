"""Check a trusted installed DSH launcher offline, without starting a profile."""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile


class PreflightError(ValueError):
    """A diagnostic safe to show without paths or subprocess output."""


def has_source(home, cwd, names):
    """Check default source names only. A file can be empty or unrelated."""
    return "DEEPSEEK_API_KEY" in names or any(path.is_file() for path in (
        home / ".credentials.yaml", home / ".env", cwd / ".env",
    ))


def supports_node(version, requirement):
    """Recognize the installed launcher's stable Node ranges, fail closed on others."""
    for clause in requirement.split("||"):
        match = re.fullmatch(r"(\^|>=)([1-9]\d*)\.(\d+)\.(\d+)", clause.strip())
        if match:
            minimum = tuple(map(int, match.groups()[1:]))
            if version >= minimum and (match[1] == ">=" or version[0] == minimum[0]):
                return True
    return False


def probe(node, package):
    if not node.is_absolute() or not package.is_absolute() or not node.is_file():
        raise PreflightError("Use absolute paths to a trusted Node executable and DSH package.")
    if os.name == "nt" and node.suffix.lower() != ".exe":
        raise PreflightError("Select node.exe directly.")
    info = json.loads((package / "package.json").read_text(encoding="utf8"))
    entry = package / "lib/bin.js"
    if (info.get("name") != "@deepseek-ai/dsh" or info["bin"]["dsh"] != "lib/bin.js"
            or not entry.is_file()):
        raise PreflightError("Check the installed @deepseek-ai/dsh package and entry point.")

    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp).resolve()
        env = {k: os.environ[k] for k in ("SystemRoot", "WINDIR") if k in os.environ}
        env.update(HOME=temp, USERPROFILE=temp, TEMP=temp, TMP=temp, TMPDIR=temp,
                   DSH_HOME=str(root / ".dsh"), DSH_AGENTS_HOME=str(root / ".agents"))

        def version(*args):
            result = subprocess.run(
                [str(node), *args, "--version"], cwd=root, env=env, stdin=subprocess.DEVNULL,
                capture_output=True, check=True, timeout=20,
            )
            return result.stdout.strip().decode("ascii")

        node_version = version()
        match = re.fullmatch(r"v(\d+)\.(\d+)\.(\d+)", node_version)
        if not match or not supports_node(tuple(map(int, match.groups())), info["engines"]["node"]):
            raise PreflightError("Check Node compatibility with engines.node in the DSH package.")
        dsh_version = version(str(entry))
        if dsh_version != info["version"] or not re.fullmatch(r"\d+\.\d+\.\d+(?:-[\w.-]+)?", dsh_version):
            raise PreflightError("DSH version does not match the installed package.")

    configured = os.environ.get("DSH_HOME", "").strip()
    home = Path(configured).expanduser() if configured else Path.home() / ".dsh"
    # A membership check on os.environ itself can fetch the value.
    source = has_source(home, Path.cwd(), list(os.environ))
    return {"node": node_version, "dsh": dsh_version, "launcher": "ok",
            "model": "unverified" if source else "blocked-no-default-source"}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--node", required=True, type=Path, help="Absolute path to node or node.exe")
    cli.add_argument("--dsh", required=True, type=Path, help="Absolute @deepseek-ai/dsh package directory")
    args = cli.parse_args()
    try:
        report = probe(args.node, args.dsh)
    except PreflightError as exc:
        cli.error(str(exc))
    except (OSError, RuntimeError, KeyError, TypeError, AttributeError, ValueError, subprocess.SubprocessError):
        cli.error("Launcher check failed. Verify paths, package metadata and Node compatibility.")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
