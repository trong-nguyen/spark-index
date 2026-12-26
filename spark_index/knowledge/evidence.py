"""Snapshot-bound evidence for an isolated onboard.py instance."""
import argparse
from collections import deque
from contextlib import closing
import json
from pathlib import Path
import sqlite3


SCHEMA = """
CREATE TABLE IF NOT EXISTS metadata(snapshot TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS edges(
    src TEXT, kind TEXT, dst TEXT, first INTEGER, last INTEGER, origin TEXT,
    PRIMARY KEY(src,kind,dst,first,last,origin)
) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS reverse_edges ON edges(dst,kind,first,last,src);
"""


def snapshot(root):
    pins = json.loads((root / "sources.json").read_text())
    return {"version": 1, "scope": (root / "scope.txt").read_text().strip(),
            "pins": {r: s["sha"] for r, s in pins.items()}}


def connect(root):
    state = snapshot(root)
    index = (root / ".cache/index.sqlite").resolve()
    if not index.is_file():
        raise ValueError("missing onboard index")
    db = sqlite3.connect(root / ".cache/evidence.sqlite")
    db.execute("ATTACH DATABASE ? AS idx", (str(index),))
    if dict(db.execute("SELECT repo,sha FROM idx.pins")) != state["pins"]:
        db.close()
        raise ValueError("incomplete index refresh")
    db.executescript(SCHEMA)
    return db


def check_file(db, node, kind):
    repo, sep, path = node.partition(":")
    if not sep or not db.execute(
        "SELECT 1 FROM idx.files WHERE repo=? AND path=? AND kind=?",
        (repo, path, kind)
    ).fetchone():
        raise ValueError(f"unknown {kind} file {node}")


def replace(db, state, stream):
    """Validate and replace one complete graph in a transaction, including deletions."""
    if json.loads(next(stream, "null")) != state:
        raise ValueError("wrong evidence scope, version or pins")
    with db:
        db.execute("DELETE FROM edges")
        db.execute("DELETE FROM metadata")
        db.execute("INSERT INTO metadata VALUES (?)", (json.dumps(state),))
        for line in stream:
            row = json.loads(line)
            src, kind, dst, origin = (row[k] for k in ("src","kind","dst","origin"))
            if not all(isinstance(v, str) and v.strip() for v in (src, dst, origin)):
                raise ValueError("empty endpoint or origin")
            first = last = 0
            if kind == "implements":
                first, last = row["first"], row["last"]
                if type(first) != int or type(last) != int or not 1 <= first <= last:
                    raise ValueError("invalid inclusive span")
            elif kind in ("affects", "covered_by"):
                check_file(db, src, "code")
            else:
                raise ValueError("unknown relation")
            check_file(db, dst, "test" if kind == "covered_by" else "code")
            db.execute("INSERT INTO edges VALUES (?,?,?,?,?,?)",
                       (src, kind, dst, first, last, origin))
    return db.execute("SELECT count(*) FROM edges").fetchone()[0]


def require_current(db, state):
    row = db.execute("SELECT snapshot FROM metadata").fetchone()
    if not row or json.loads(row[0]) != state:
        raise ValueError("missing or stale evidence, import a matching snapshot")


def feature(db, key):
    return list(db.execute("""
        SELECT dst,first,last,origin FROM edges
        WHERE src=? AND kind='implements' ORDER BY dst,first,last,origin""", (key,)))


def impact(db, node, line, depth=2, budget=500):
    """Breadth first. Keep one shortest evidence chain per result."""
    check_file(db, node, "code")
    if line < 1 or not 0 <= depth <= 8 or not 1 <= budget <= 10000:
        raise ValueError("expected positive line, depth 0..8 and budget 1..10000")
    queue = deque([(node, [])])
    seen = {node}
    result = {"features": {}, "tests": {}, "truncated": False, "edges_read": 0}
    while queue:
        current, chain = queue.popleft()
        # Only the original file has a known changed line.
        queries = [
            ("""SELECT 'implements',src,origin,first,last FROM edges
                WHERE dst=? AND kind='implements' AND (? OR ? BETWEEN first AND last)
                ORDER BY first,last,src,origin""", (current, bool(chain), line)),
            ("""SELECT kind,dst,origin,first,last FROM edges
                WHERE src=? AND kind='covered_by' ORDER BY dst,origin""", (current,)),
            ("""SELECT kind,dst,origin,first,last FROM edges
                WHERE src=? AND kind='affects' ORDER BY dst,origin""", (current,))
        ]
        for sql, args in (queries if len(chain) < depth else queries[:2]):
            for kind, target, origin, first, last in db.execute(sql, args):
                if result["edges_read"] == budget:
                    result["truncated"] = True
                    return result
                result["edges_read"] += 1
                step = dict(src=current, kind=kind, dst=target, origin=origin)
                if kind == "implements":
                    step.update(src=target, dst=current, first=first, last=last)
                    result["features"].setdefault(target, chain + [step])
                elif kind == "covered_by":
                    result["tests"].setdefault(target, chain + [step])
                elif target not in seen:
                    seen.add(target)
                    queue.append((target, chain + [step]))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("snapshot")
    for name in ("load", "evaluate"):
        commands.add_parser(name).add_argument("file", type=Path)
    commands.add_parser("feature").add_argument("key")
    change = commands.add_parser("impact")
    change.add_argument("node")
    change.add_argument("line", type=int)
    change.add_argument("--depth", type=int, default=2)
    change.add_argument("--budget", type=int, default=500)
    args = parser.parse_args()
    state = snapshot(args.root)
    with closing(connect(args.root)) as db:
        if args.action == "snapshot":
            print(json.dumps(state, sort_keys=True))
            return
        if args.action == "load":
            with args.file.open(encoding="utf-8-sig") as stream:
                result = {"edges": replace(db, state, stream)}
        else:
            db.execute("BEGIN")
            require_current(db, state)
            if args.action == "feature":
                result = feature(db, args.key)
            elif args.action == "impact":
                result = impact(db, args.node, args.line, args.depth, args.budget)
            else:
                from spark_index.evaluation.benchmark import evaluate
                with args.file.open(encoding="utf-8-sig") as stream:
                    result = evaluate(db, state, stream)
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()

