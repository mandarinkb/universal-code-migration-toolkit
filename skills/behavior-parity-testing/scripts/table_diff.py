#!/usr/bin/env python3
"""Compare DB table snapshots (CSV/TSV dumps with a header row) between source and target.

Give two files, or two directories whose files are matched by name (orders.tsv vs orders.tsv).
Rows are matched by key columns, so physical order does not matter. NULL and empty string
are kept distinct, because the difference is often observable in legacy systems.

Producing dumps (always ORDER BY the key, and dump the same columns on both sides):
  MySQL:      mysql -B -e "SELECT * FROM orders ORDER BY id" appdb > orders.tsv     (NULL is 'NULL')
  PostgreSQL: psql -c "\\copy (SELECT * FROM orders ORDER BY id) TO 'orders.csv' CSV HEADER"   (NULL is empty)
  SQLite:     sqlite3 -header -csv app.db "SELECT * FROM orders ORDER BY id" > orders.csv

Result sets from stored procedures: use --key @row when row order is part of the contract
(rows are matched by position), or real key columns when it is not.

Usage:
  table_diff.py SRC TGT --key id [--key-for orders=order_id,line_no] [--ignore-col updated_at]
                [--format tsv|csv] [--null-token NULL] [--src-encoding cp874] [--report OUT.md]

Python 3.8+, standard library only. Exit 0 = identical, 1 = differences, 2 = error.
"""
import argparse
import csv
import io
import os
import sys

MYSQL_ESCAPES = {"\\t": "\t", "\\n": "\n", "\\\\": "\\", "\\0": "\0"}


def _unescape_mysql(v):
    if "\\" not in v:
        return v
    out, i = [], 0
    while i < len(v):
        two = v[i:i + 2]
        if two in MYSQL_ESCAPES:
            out.append(MYSQL_ESCAPES[two])
            i += 2
        else:
            out.append(v[i])
            i += 1
    return "".join(out)


class NullValue:
    def __repr__(self):
        return "NULL"


NULL = NullValue()


def read_table(path, fmt, null_token, encoding):
    with open(path, "rb") as fh:
        raw = fh.read()
    text = raw.decode(encoding)
    if text.startswith("\ufeff"):
        text = text[1:]
    fmt = fmt or ("csv" if path.lower().endswith(".csv") else "tsv")
    if fmt == "tsv":
        lines = text.split("\n")
        if lines and lines[-1] == "":
            lines.pop()
        rows = [[_unescape_mysql(c) for c in ln.rstrip("\r").split("\t")] for ln in lines]
    else:
        rows = list(csv.reader(io.StringIO(text)))
    if not rows:
        return [], []
    header, body = rows[0], rows[1:]
    if null_token is not None:
        body = [[NULL if c == null_token else c for c in r] for r in body]
    return header, body


def diff_table(name, a_path, b_path, keys, ignore, args):
    ah, arows = read_table(a_path, args.format, args.null_token, args.src_encoding)
    bh, brows = read_table(b_path, args.format, args.null_token, args.tgt_encoding)
    res = {"table": name, "columns_only_in_source": [c for c in ah if c not in bh],
           "columns_only_in_target": [c for c in bh if c not in ah],
           "rows_source": len(arows), "rows_target": len(brows),
           "missing_in_target": [], "extra_in_target": [], "changed": [], "duplicate_keys": []}
    positional = keys == ["@row"]
    missing_keys = [] if positional else [k for k in keys if k not in ah or k not in bh]
    if missing_keys:
        res["error"] = "key column(s) %s not present in both headers" % missing_keys
        return res
    cols = [c for c in ah if c in bh and c not in ignore]

    def index(header, rows, side):
        pos = {c: i for i, c in enumerate(header)}
        out = {}
        for n, r in enumerate(rows, 1):
            if len(r) != len(header):
                res.setdefault("malformed_rows", []).append({"side": side, "row": r[:6]})
                continue
            k = (str(n),) if positional else tuple(r[pos[c]] for c in keys)
            if k in out:
                res["duplicate_keys"].append({"side": side, "key": list(map(str, k))})
            out[k] = {c: r[pos[c]] for c in cols}
        return out

    ai, bi = index(ah, arows, "source"), index(bh, brows, "target")
    for k in ai:
        if k not in bi:
            res["missing_in_target"].append(list(map(str, k)))
    for k in bi:
        if k not in ai:
            res["extra_in_target"].append(list(map(str, k)))
    for k in ai:
        if k in bi:
            changes = {c: [repr(ai[k][c]) if ai[k][c] is NULL else ai[k][c],
                           repr(bi[k][c]) if bi[k][c] is NULL else bi[k][c]]
                       for c in cols if not _same(ai[k][c], bi[k][c])}
            if changes:
                res["changed"].append({"key": list(map(str, k)), "columns": changes})
    return res


def _same(a, b):
    if a is NULL or b is NULL:
        return a is b
    return a == b


def has_diff(r):
    return bool(r.get("error") or r["missing_in_target"] or r["extra_in_target"] or r["changed"]
                or r["columns_only_in_source"] or r["columns_only_in_target"] or r["duplicate_keys"]
                or r.get("malformed_rows"))


def render(results, limit):
    L = ["# Table diff", "", "| Table | Source rows | Target rows | Missing | Extra | Changed | Result |",
         "|---|---|---|---|---|---|---|"]
    for r in results:
        if r.get("error"):
            L.append("| %s | | | | | | ERROR: %s |" % (r["table"], r["error"]))
            continue
        L.append("| %s | %d | %d | %d | %d | %d | %s |" % (
            r["table"], r["rows_source"], r["rows_target"], len(r["missing_in_target"]),
            len(r["extra_in_target"]), len(r["changed"]), "DIFF" if has_diff(r) else "MATCH"))
    for r in results:
        if not has_diff(r) or r.get("error"):
            continue
        L += ["", "## %s" % r["table"]]
        for label, key in (("Columns only in source", "columns_only_in_source"),
                           ("Columns only in target", "columns_only_in_target")):
            if r[key]:
                L.append("- %s: %s" % (label, ", ".join("`%s`" % c for c in r[key])))
        if r["duplicate_keys"]:
            L.append("- Duplicate keys (key choice is wrong or data is not unique): %s" %
                     r["duplicate_keys"][:limit])
        if r.get("malformed_rows"):
            L.append("- Rows whose column count does not match the header: %d (check delimiter/escaping)" %
                     len(r["malformed_rows"]))
        if r["missing_in_target"]:
            L.append("- Missing in target: %s" % ", ".join(map(str, r["missing_in_target"][:limit])))
        if r["extra_in_target"]:
            L.append("- Extra in target: %s" % ", ".join(map(str, r["extra_in_target"][:limit])))
        if r["changed"]:
            L += ["", "| Key | Column | Source | Target |", "|---|---|---|---|"]
            for ch in r["changed"][:limit]:
                for col, (a, b) in ch["columns"].items():
                    L.append("| %s | `%s` | `%s` | `%s` |" % (",".join(ch["key"]), col, _cell(a), _cell(b)))
            if len(r["changed"]) > limit:
                L.append("| … | %d more rows | | |" % (len(r["changed"]) - limit))
    return "\n".join(L) + "\n"


def _cell(v):
    v = str(v)
    if v == "":
        return "''"
    return v.replace("|", "\\|").replace("\n", "\\n")[:80]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source")
    ap.add_argument("target")
    ap.add_argument("--key", default="id", help="default key column(s), comma-separated; '@row' compares by row "
                    "position (for result sets whose order is part of the contract)")
    ap.add_argument("--key-for", action="append", default=[], help="TABLE=col1,col2 (repeatable)")
    ap.add_argument("--ignore-col", action="append", default=[],
                    help="column to ignore everywhere, or TABLE.col (repeatable). Document why in PARITY_REPORT.md")
    ap.add_argument("--format", choices=["tsv", "csv"], help="default: by file extension (.csv -> csv, else tsv)")
    ap.add_argument("--null-token", default="NULL", help="cell text that means SQL NULL (MySQL -B: NULL). "
                    "Use --null-token '' only if empty string cannot occur")
    ap.add_argument("--src-encoding", default="utf-8", help="e.g. cp874 for a TIS-620 dump")
    ap.add_argument("--tgt-encoding", default="utf-8")
    ap.add_argument("--report")
    ap.add_argument("--limit", type=int, default=50)
    args = ap.parse_args(argv)

    key_for = {}
    for item in args.key_for:
        t, _, cols = item.partition("=")
        key_for[t] = [c.strip() for c in cols.split(",") if c.strip()]
    default_keys = [c.strip() for c in args.key.split(",") if c.strip()]

    if os.path.isdir(args.source) != os.path.isdir(args.target):
        print("error: give two files or two directories", file=sys.stderr)
        return 2
    if os.path.isdir(args.source):
        a_files = {f for f in os.listdir(args.source) if f.endswith((".tsv", ".csv", ".txt"))}
        b_files = {f for f in os.listdir(args.target) if f.endswith((".tsv", ".csv", ".txt"))}
        pairs = [(f, os.path.join(args.source, f), os.path.join(args.target, f)) for f in sorted(a_files & b_files)]
        only = sorted(a_files ^ b_files)
    else:
        pairs = [(os.path.basename(args.source), args.source, args.target)]
        only = []

    results = []
    try:
        for fname, a, b in pairs:
            table = os.path.splitext(fname)[0]
            ignore = {c.split(".", 1)[-1] for c in args.ignore_col if "." not in c or c.startswith(table + ".")}
            results.append(diff_table(table, a, b, key_for.get(table, default_keys), ignore, args))
    except (OSError, UnicodeDecodeError) as e:
        print("error: %s" % e, file=sys.stderr)
        return 2
    report = render(results, args.limit)
    if only:
        report += "\nTables present on one side only: %s\n" % ", ".join(only)
    if args.report:
        with open(args.report, "w", encoding="utf-8") as fh:
            fh.write(report)
        print("wrote %s" % args.report)
    else:
        sys.stdout.write(report)
    return 1 if (only or any(has_diff(r) for r in results)) else 0


if __name__ == "__main__":
    sys.exit(main())
