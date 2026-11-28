#!/usr/bin/env python3
"""Scan a legacy source tree (or SQL/CSV dumps) for encoding facts.

Reports:
  * files that are not valid UTF-8, and whether they look like TIS-620 / windows-874
  * charset declarations in code and config (HTML meta, SET NAMES, CODEPAGE, ...)
  * text that looks like Thai mojibake (TIS-620 or UTF-8 bytes shown as latin1)

Read-only. Python 3.8+, standard library only.

Usage:
  detect_encoding.py <path> [--report OUT.md] [--exclude DIR ...] [--max-list N]
"""
import argparse
import os
import re
import sys
from collections import Counter, defaultdict

TEXT_EXT = {
    ".php", ".php3", ".php4", ".php5", ".phtml", ".inc", ".tpl",
    ".asp", ".asa", ".aspx", ".ascx", ".vbs", ".config",
    ".jsp", ".jspf", ".java", ".properties", ".xml", ".tld",
    ".pl", ".pm", ".cgi", ".t",
    ".html", ".htm", ".shtml", ".js", ".css",
    ".sql", ".csv", ".tsv", ".txt", ".ini", ".conf", ".cnf", ".htaccess",
    ".py", ".rb", ".cs", ".vb", ".cfm",
}
DEFAULT_EXCLUDE = {".git", ".svn", ".hg", "node_modules", "migration"}

DECLARATIONS = [
    ("charset= (HTML/HTTP/config)", re.compile(rb"(?<!DEFAULT )charset\s*=\s*[\"']?([A-Za-z0-9_\-]+)", re.I)),
    ("SQL SET NAMES", re.compile(rb"SET\s+NAMES\s+[\"']?(\w+)", re.I)),
    ("SQL CHARACTER SET / DEFAULT CHARSET", re.compile(rb"(?:CHARACTER\s+SET|DEFAULT\s+CHARSET)\s*=?\s*[\"']?(\w+)(?![\w\-])", re.I)),
    ("SQL COLLATE", re.compile(rb"COLLATE\s*=?\s*[\"']?(\w+)", re.I)),
    ("PHP mysql(i)_set_charset", re.compile(rb"mysqli?_set_charset\s*\([^)]*?[\"'](\w+)[\"']", re.I)),
    ("PHP set_charset method", re.compile(rb"->\s*set_charset\s*\(\s*[\"'](\w+)", re.I)),
    ("PHP default_charset", re.compile(rb"default_charset[\"']?\s*[,=]\s*[\"']?([\w\-]+)", re.I)),
    ("PHP mb_internal_encoding", re.compile(rb"mb_internal_encoding\s*\(\s*[\"']([\w\-]+)", re.I)),
    ("iconv / mb_convert_encoding", re.compile(rb"(?:iconv|mb_convert_encoding)\s*\(([^)]{0,80})\)", re.I)),
    ("ASP CODEPAGE", re.compile(rb"CODEPAGE\s*=\s*(\d+)", re.I)),
    ("ASP Response.Charset", re.compile(rb"Response\.Charset\s*=\s*\"([^\"]+)\"", re.I)),
    ("ASP Session/Response.CodePage", re.compile(rb"(?:Session|Response)\.CodePage\s*=\s*(\d+)", re.I)),
    ("ASP LCID", re.compile(rb"(?:Session|Response)\.LCID\s*=\s*(\d+)|LCID\s*=\s*(\d+)", re.I)),
    ("JSP pageEncoding", re.compile(rb"pageEncoding\s*=\s*\"([^\"]+)\"", re.I)),
    ("Java setCharacterEncoding", re.compile(rb"setCharacterEncoding\s*\(\s*\"([^\"]+)\"", re.I)),
    ("Java getBytes/new String charset", re.compile(rb"(?:getBytes|new\s+String)\s*\([^)]*\"((?:ISO|TIS|UTF|windows|x-windows|cp|MS)[\w\-]*)\"", re.I)),
    ("Tomcat URIEncoding", re.compile(rb"URIEncoding\s*=\s*\"([^\"]+)\"", re.I)),
    ("JDBC characterEncoding", re.compile(rb"characterEncoding=([\w\-]+)", re.I)),
    ("Java Thai locale", re.compile(rb"new\s+Locale\s*\(\s*\"th\"\s*,\s*\"TH\"|th_TH|th-TH", re.I)),
    ("Perl use utf8 / encoding layer", re.compile(rb"^\s*use\s+utf8\b|:encoding\(([^)]+)\)|Encode::(?:en|de)code\s*\(\s*['\"]([^'\"]+)", re.I | re.M)),
    ("setlocale", re.compile(rb"setlocale\s*\(([^)]{0,60})\)", re.I)),
]

# TIS-620 Thai byte range; windows-874 adds 0x80-0x9F punctuation.
THAI_BYTE = re.compile(rb"[\xa1-\xfb]")
CP874_PUNCT = {0x80, 0x85, 0x91, 0x92, 0x93, 0x94, 0x95, 0x96, 0x97}
# UTF-8 Thai rendered as cp1252/latin1: lead byte E0 shows as 'à', then B8/B9 as '¸'/'¹'.
UTF8_AS_LATIN1 = re.compile("à[¸¹].")
# Runs of latin1 letters that decode to Thai when re-read as TIS-620 bytes.
LATIN1_RUN = re.compile("[¡-û]{4,}")


def classify_bytes(data):
    """Return (encoding_label, detail)."""
    if not data:
        return "empty", ""
    if data.startswith(b"\xef\xbb\xbf"):
        try:
            data[3:].decode("utf-8")
            return "utf-8-bom", ""
        except UnicodeDecodeError:
            return "invalid (BOM + non-UTF-8)", ""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as e:
        thai = len(THAI_BYTE.findall(data))
        high = sum(1 for b in data if b >= 0x80)
        cp874_punct = sum(1 for b in data if b in CP874_PUNCT)
        has_cp874_punct = cp874_punct > 0
        if thai and (thai + cp874_punct) / high > 0.9:
            label = "windows-874 (cp874)" if has_cp874_punct else "TIS-620 / cp874"
            return label, "%d Thai bytes" % thai
        return "non-UTF-8 (unknown 8-bit)", "first bad byte at offset %d" % e.start
    if all(ord(c) < 128 for c in text):
        return "ascii", ""
    if any("฀" <= c <= "๿" for c in text):
        return "utf-8 (contains Thai)", ""
    return "utf-8", ""


def mojibake_samples(text):
    """Heuristic samples of Thai mojibake inside correctly-decoded text."""
    out = []
    for m in UTF8_AS_LATIN1.finditer(text):
        out.append(("UTF-8 Thai shown as latin1", text[max(0, m.start() - 10): m.end() + 20]))
        break
    for m in LATIN1_RUN.finditer(text):
        run = m.group(0)
        if UTF8_AS_LATIN1.search(run):
            continue  # already reported as UTF-8 mojibake
        try:
            decoded = run.encode("latin1").decode("cp874")
        except (UnicodeEncodeError, UnicodeDecodeError):
            continue
        thai = sum(1 for c in decoded if "฀" <= c <= "๿")
        consonants = sum(1 for c in decoded if "ก" <= c <= "ฮ")
        if thai == len(decoded) and consonants >= 2:
            out.append(("TIS-620 bytes shown as latin1", "%s  →  %s" % (run, decoded)))
            if len(out) >= 3:
                break
    return out


def line_of(data, pos):
    return data.count(b"\n", 0, pos) + 1


def scan(root, excludes):
    files = []
    if os.path.isfile(root):
        files = [root]
    else:
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in excludes]
            for fn in filenames:
                ext = os.path.splitext(fn)[1].lower()
                if ext in TEXT_EXT or fn.lower() in (".htaccess", "global.asa", "web.config"):
                    files.append(os.path.join(dirpath, fn))
    results = []
    decls = []
    moji = []
    for path in sorted(files):
        try:
            with open(path, "rb") as fh:
                data = fh.read()
        except OSError as e:
            results.append((path, "unreadable", str(e)))
            continue
        label, detail = classify_bytes(data)
        results.append((path, label, detail))
        for name, rx in DECLARATIONS:
            for m in rx.finditer(data):
                val = next((g for g in m.groups() if g), m.group(0))
                decls.append((name, val.decode("latin1", "replace").strip()[:80], path, line_of(data, m.start())))
        if label.startswith("utf-8") or label == "ascii":
            text = data.decode("utf-8-sig", "replace")
            for kind, sample in mojibake_samples(text):
                moji.append((path, kind, sample.replace("\n", " ")))
    return results, decls, moji


def render(root, results, decls, moji, max_list):
    rel = lambda p: os.path.relpath(p, root) if os.path.isdir(root) else p
    counts = Counter(label for _, label, _ in results)
    lines = ["# Encoding scan", "", "Scanned: `%s` (%d files)" % (root, len(results)), "",
             "## Files by encoding", "", "| Encoding | Files |", "|---|---|"]
    for label, n in counts.most_common():
        lines.append("| %s | %d |" % (label, n))
    non_utf8 = [(p, l, d) for p, l, d in results if not (l.startswith("utf-8") or l in ("ascii", "empty"))]
    lines += ["", "## Non-UTF-8 files", ""]
    if non_utf8:
        lines += ["| File | Encoding | Detail |", "|---|---|---|"]
        for p, l, d in non_utf8[:max_list]:
            lines.append("| `%s` | %s | %s |" % (rel(p), l, d))
        if len(non_utf8) > max_list:
            lines.append("| … | %d more | |" % (len(non_utf8) - max_list))
    else:
        lines.append("None.")
    lines += ["", "## Charset declarations", ""]
    if decls:
        grouped = defaultdict(list)
        for name, val, p, ln in decls:
            grouped[(name, val.lower())].append("%s:%d" % (rel(p), ln))
        lines += ["| Kind | Value | Count | Examples |", "|---|---|---|---|"]
        for (name, val), locs in sorted(grouped.items()):
            ex = ", ".join("`%s`" % l for l in locs[:3])
            lines.append("| %s | `%s` | %d | %s |" % (name, val.replace("|", "\\|"), len(locs), ex))
    else:
        lines.append("None found. The effective charset then comes from server/runtime defaults; check php.ini, IIS, container and DB server config.")
    lines += ["", "## Possible Thai mojibake (heuristic)", ""]
    if moji:
        lines += ["| File | Kind | Sample |", "|---|---|---|"]
        for p, k, s in moji[:max_list]:
            lines.append("| `%s` | %s | `%s` |" % (rel(p), k, s.replace("|", "\\|").replace("`", "'")[:120]))
    else:
        lines.append("None detected.")
    lines += ["", "## Interpretation notes", "",
              "- Mixed encodings across files usually mean the app changed charset over time; check whether DB rows are mixed too (by date range).",
              "- Declarations in code are what the app *asks for*; the bytes actually stored in the DB decide the truth. Verify with `SELECT HEX(col)`.",
              "- Mojibake detection is heuristic. Confirm each hit by reading the bytes.",
              ""]
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("path")
    ap.add_argument("--report", help="write Markdown report here (default: stdout)")
    ap.add_argument("--exclude", action="append", default=[], help="directory name to skip (repeatable)")
    ap.add_argument("--max-list", type=int, default=50)
    args = ap.parse_args(argv)
    if not os.path.exists(args.path):
        ap.error("path not found: %s" % args.path)
    results, decls, moji = scan(args.path, DEFAULT_EXCLUDE | set(args.exclude))
    report = render(args.path, results, decls, moji, args.max_list)
    if args.report:
        os.makedirs(os.path.dirname(os.path.abspath(args.report)), exist_ok=True)
        with open(args.report, "w", encoding="utf-8") as fh:
            fh.write(report)
        print("wrote %s (%d files scanned)" % (args.report, len(results)))
    else:
        sys.stdout.write(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
