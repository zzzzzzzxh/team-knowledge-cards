"""Search the shared Markdown knowledge cards using a temporary SQLite FTS5 index."""

import argparse
from pathlib import Path
import re
import sqlite3
import sys


def query_cards(root, queries, limit):
    """Return ranked filenames, titles and excerpts. Index content lives in memory."""
    root = root.resolve()
    library = root / "knowledge"
    terms = list(dict.fromkeys(re.findall(r"[^\W_]+", " ".join(queries).casefold())))
    if not terms:
        raise ValueError("Provide a symptom, component or evidence field in the query.")
    if library.resolve() != library:
        raise ValueError("Use a knowledge/ directory inside the selected library.")
    if not library.exists() and (root / "skills/distill-uni-agent-runs/SKILL.md").is_file():
        return []  # A fresh checkout has no cards until the first approved write.
    if not library.is_dir():
        raise ValueError(f"No knowledge library under {root}. Check --root.")
    expression = " OR ".join(f'"{term}"' for term in terms)
    rows = []
    for file in sorted(library.rglob("*.md")):
        # Do not include linked files outside the library.
        if not file.is_file() or library not in file.resolve().parents:
            continue
        content = file.read_text(encoding="utf-8-sig")
        lines = content.splitlines()
        title = next((line[2:].strip() for line in lines if line.startswith("# ")), file.stem)
        rows.append((file.relative_to(root).as_posix(), title, "\n".join(
            line for line in lines if not line.startswith("# ")
        )))

    with sqlite3.connect(":memory:") as db:
        try:
            db.execute(
                "CREATE VIRTUAL TABLE cards USING fts5(path UNINDEXED, title, body, "
                "tokenize='porter unicode61')"
            )
        except sqlite3.OperationalError as exc:
            raise ValueError("SQLite FTS5 is unavailable. Search knowledge/ with your host's text search.") from exc
        db.executemany("INSERT INTO cards(path, title, body) VALUES (?, ?, ?)", rows)
        return db.execute(
            "SELECT path, title, snippet(cards, 2, '', '', ' … ', 22) "
            "FROM cards WHERE cards MATCH ? ORDER BY bm25(cards, 0, 4, 1), path LIMIT ?",
            (expression, limit),
        ).fetchall()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query", nargs="+", help="Use concrete error text or identifiers. Add English terms for English cards.")
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="Library directory containing knowledge/")
    parser.add_argument("--limit", type=int, default=5)
    args = parser.parse_args()
    if args.limit < 1:
        parser.error("--limit must be positive")
    try:
        cards = query_cards(args.root.resolve(), args.query, args.limit)
    except (OSError, ValueError, sqlite3.Error) as exc:
        parser.exit(2, f"{exc}\n")
    if not cards:
        print("No matching cards. Try an error string or an English synonym.", file=sys.stderr)
    for path, title, excerpt in cards:
        print(f"{path}\n{title}\n{' '.join(excerpt.split())}\n")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()
