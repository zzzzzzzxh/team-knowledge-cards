"""Map the two portable slash names to native dollar mentions for a fresh Codex CLI job."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys


def as_prompt(command, text):
    qualified = "/team-knowledge-cards:"
    name = command[len(qualified):] if command.startswith(qualified) else command[1:]
    if not command.startswith("/") or name not in ("knowledge-use", "knowledge-distill"):
        raise ValueError("Unknown knowledge command")
    root = Path(__file__).resolve().parents[2]
    skills = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex").expanduser() / "skills"
    source = root / "skills" / name
    managed = (skills.parent / ".team-knowledge-install.json").is_file()
    if managed:
        # Reuse the installer's ownership, collision and integrity checks. Never pass the task to it.
        result = subprocess.run(
            [sys.executable, "-IB", str(root / "install.py"), "status", "--client", "codex"],
            capture_output=True,
        )
        if result.returncode:
            raise ValueError("Check the original checkout with install.py status --client codex.")
    connected = root.parent == skills.resolve() or (skills / name).resolve() == source
    if connected:
        use_namespace = (root / ".claude-plugin/plugin.json").is_file()
    elif managed:
        # Client copies live outside the plugin tree and register short names.
        use_namespace = False
    else:
        use_namespace = command.startswith(qualified)
    prefix = "$team-knowledge-cards:" if use_namespace else "$"
    return prefix + name + (" " + text if text else "")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("command", choices=(
        "/knowledge-use", "/knowledge-distill",
        "/team-knowledge-cards:knowledge-use", "/team-knowledge-cards:knowledge-distill",
    ))
    cli.add_argument("text", nargs="?", default="")
    cli.add_argument("--print", action="store_true", help="Print the translated prompt without starting a client.")
    args = cli.parse_args()
    try:
        prompt = as_prompt(args.command, args.text)
    except (ValueError, OSError) as exc:
        cli.error(str(exc))
    if args.print:
        sys.stdout.reconfigure(encoding="utf-8")
        print(prompt)
        return
    if not args.text.strip():
        cli.error("A fresh job has no previous conversation. Supply a task or a selected input path.")
    client = shutil.which("codex.cmd" if sys.platform == "win32" else "codex")
    if not client:
        cli.error("Codex CLI not found")
    # Only fixed options are passed to the shell shim. User text travels exclusively on stdin.
    raise SystemExit(subprocess.run([client, "exec", "--sandbox", "read-only", "-"],
                                    input=(prompt + "\n").encode("utf-8")).returncode)


if __name__ == "__main__":
    main()
