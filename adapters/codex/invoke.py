"""Map the two portable slash names to native dollar mentions for a fresh Codex CLI job."""

import argparse
import shutil
import subprocess
import sys


def as_prompt(command, text):
    if command not in ("/knowledge-use", "/knowledge-distill"):
        raise ValueError("Unknown knowledge command")
    return "$" + command[1:] + (" " + text if text else "")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("command", choices=("/knowledge-use", "/knowledge-distill"))
    cli.add_argument("text", nargs="?", default="")
    cli.add_argument("--print", action="store_true", help="Print the translated prompt without starting a client.")
    args = cli.parse_args()
    prompt = as_prompt(args.command, args.text)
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
