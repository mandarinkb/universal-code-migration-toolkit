#!/usr/bin/env python3
"""HTTP golden-master capture and diff for source-vs-target parity.

  capture  run every case in cases.json against one base URL and save raw responses
  diff     compare two captures (source vs target, or source run 1 vs run 2)

Each case gets its own cookie jar, so multi-step cases (login -> action -> view)
share a session the same way a browser would. Redirects are NOT followed: the
redirect itself (status + Location) is part of the observable behavior.

Python 3.8+, standard library only.

  http_parity.py capture --cases cases.json --base-url http://localhost:8081 --out capture/source
  http_parity.py diff capture/source capture/target --normalize normalize.json --report PARITY_HTTP.md

cases.json and normalize.json formats: see ../references/http-golden-master.md
Exit codes: 0 = no differences, 1 = differences found, 2 = usage/input error.
"""
import argparse
import base64
import datetime
import difflib
import http.cookiejar
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

# ---------------------------------------------------------------- capture


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _subst(value, vars_):
    if isinstance(value, str):
        return re.sub(r"\{\{(\w+)\}\}", lambda m: vars_.get(m.group(1), m.group(0)), value)
    if isinstance(value, list):
        return [_subst(v, vars_) for v in value]
    if isinstance(value, dict):
        return {k: _subst(v, vars_) for k, v in value.items()}
    return value


def _encode_pairs(mapping, charset):
    """dict -> urlencoded string. List values repeat the key (a[]=1&a[]=2)."""
    pairs = []
    for k, v in mapping.items():
        for item in (v if isinstance(v, list) else [v]):
            pairs.append((k, "" if item is None else str(item)))
    return urllib.parse.urlencode(pairs, encoding=charset)


def _build_request(base_url, step, defaults, charset):
    url = base_url.rstrip("/") + "/" + step["path"].lstrip("/")
    if step.get("query"):
        url += ("&" if "?" in url else "?") + _encode_pairs(step["query"], charset)
    method = step.get("method", "GET").upper()
    headers = dict(defaults.get("headers", {}))
    headers.update(step.get("headers", {}))
    data = None
    if "form" in step:
        data = _encode_pairs(step["form"], charset).encode("ascii")
        headers.setdefault("Content-Type", "application/x-www-form-urlencoded")
    elif "json" in step:
        data = json.dumps(step["json"], ensure_ascii=False).encode("utf-8")
        headers.setdefault("Content-Type", "application/json")
    elif "body" in step:
        data = step["body"].encode(charset)
    elif "body_base64" in step:
        data = base64.b64decode(step["body_base64"])
    return urllib.request.Request(url, data=data, headers=headers, method=method)


def _charset_of(content_type):
    m = re.search(r"charset\s*=\s*\"?([\w\-]+)", content_type or "", re.I)
    return m.group(1).lower() if m else None


def capture(args):
    with open(args.cases, encoding="utf-8") as fh:
        spec = json.load(fh)
    cases = spec["cases"] if isinstance(spec, dict) else spec
    defaults = spec.get("defaults", {}) if isinstance(spec, dict) else {}
    if args.only:
        wanted = set(args.only)
        cases = [c for c in cases if c["id"] in wanted]
    os.makedirs(args.out, exist_ok=True)
    manifest = {
        "base_url": args.base_url,
        "label": args.label,
        "request_charset": args.request_charset,
        "captured_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "cases_file": os.path.abspath(args.cases),
        "cases": {},
    }
    errors = 0
    for case in cases:
        cid = case["id"]
        if not re.match(r"^[\w.\-]+$", cid):
            print("case id %r must be [A-Za-z0-9_.-]" % cid, file=sys.stderr)
            return 2
        if case.get("skip"):
            manifest["cases"][cid] = {"skipped": case.get("skip")}
            continue
        cdir = os.path.join(args.out, cid)
        os.makedirs(cdir, exist_ok=True)
        jar = http.cookiejar.CookieJar()
        opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar), NoRedirect)
        # Browsers encode form/query data in the *page's* charset, so this follows the system
        # being captured: --request-charset overrides cases.json for that run.
        charset = args.request_charset or case.get("request_charset", defaults.get("request_charset", "utf-8"))
        vars_ = dict(defaults.get("vars", {}))
        vars_.update(case.get("vars", {}))
        steps_meta = []
        for i, raw_step in enumerate(case["steps"], 1):
            step = _subst(raw_step, vars_)
            req = _build_request(args.base_url, step, defaults, charset)
            t0 = time.time()
            try:
                resp = opener.open(req, timeout=args.timeout)
                status, hdrs, body = resp.status, resp.headers, resp.read()
            except urllib.error.HTTPError as e:  # 3xx (not followed), 4xx, 5xx
                status, hdrs, body = e.code, e.headers, e.read()
            except (urllib.error.URLError, OSError) as e:
                errors += 1
                steps_meta.append({"step": i, "error": str(e)})
                print("[%s step %d] request failed: %s" % (cid, i, e), file=sys.stderr)
                break
            elapsed = round((time.time() - t0) * 1000)
            headers_list = [[k.lower(), v] for k, v in hdrs.items()]
            name = "step-%02d" % i
            with open(os.path.join(cdir, name + ".body"), "wb") as fh:
                fh.write(body)
            meta = {
                "step": i,
                "request": {"method": req.get_method(), "url": req.full_url,
                            "form": step.get("form"), "json": step.get("json"), "query": step.get("query")},
                "status": status,
                "headers": headers_list,
                "set_cookie": hdrs.get_all("Set-Cookie") or [],
                "charset": _charset_of(hdrs.get("Content-Type")),
                "body_bytes": len(body),
                "elapsed_ms": elapsed,
            }
            with open(os.path.join(cdir, name + ".json"), "w", encoding="utf-8") as fh:
                json.dump(meta, fh, ensure_ascii=False, indent=2)
            steps_meta.append({"step": i, "status": status})
            # extract values for later steps, e.g. CSRF tokens or created IDs
            for var, rx in (step.get("extract") or {}).items():
                text = body.decode(meta["charset"] or charset, "replace")
                m = re.search(rx, text)
                if m:
                    vars_[var] = m.group(1) if m.groups() else m.group(0)
                else:
                    print("[%s step %d] extract %s: no match" % (cid, i, var), file=sys.stderr)
        manifest["cases"][cid] = {"steps": steps_meta}
        print("%-40s %s" % (cid, " ".join(str(s.get("status", "ERR")) for s in steps_meta)))
    with open(os.path.join(args.out, "manifest.json"), "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, ensure_ascii=False, indent=2)
    print("captured %d cases into %s%s" % (len(manifest["cases"]), args.out,
                                             " (%d request errors)" % errors if errors else ""))
    return 2 if errors else 0


# ---------------------------------------------------------------- diff

DEFAULT_COMPARE_HEADERS = ["content-type", "location", "content-disposition"]


def load_normalize(path):
    cfg = {"default_charset": "utf-8", "html_whitespace": True, "compare_headers": DEFAULT_COMPARE_HEADERS,
           "compare_charset": True, "cookie_aliases": {}, "ignore_cookies": [], "rules": [],
           "location_strip_origin": True, "max_diff_lines": 40}
    if path:
        with open(path, encoding="utf-8") as fh:
            cfg.update(json.load(fh))
    for r in cfg["rules"]:
        if not r.get("reason"):
            raise SystemExit("normalize rule %r has no 'reason'. Every normalization must say why "
                             "the value is nondeterministic or an approved difference." % r.get("pattern"))
        r["_rx"] = re.compile(r["pattern"], re.S if r.get("dotall") else 0)
        r.setdefault("scope", "body")
    return cfg


def _apply_rules(text, scope, cfg, case_id, used):
    for r in cfg["rules"]:
        if r["scope"] != scope:
            continue
        if r.get("cases") and case_id not in r["cases"]:
            continue
        new = r["_rx"].sub(r.get("replace", "<NORMALIZED>"), text)
        if new != text:
            used.add(r["pattern"])
        text = new
    return text


def _decode(body, charset, cfg):
    cs = charset or cfg["default_charset"]
    alias = {"tis-620": "cp874", "tis620": "cp874", "windows-874": "cp874", "x-windows-874": "cp874"}
    try:
        return body.decode(alias.get(cs.lower(), cs), "replace")
    except LookupError:
        return body.decode("utf-8", "replace")


def _norm_body(text, content_type, cfg, case_id, used):
    text = _apply_rules(text, "body", cfg, case_id, used)
    ct = (content_type or "").lower()
    if "json" in ct:
        try:
            return json.dumps(json.loads(text), ensure_ascii=False, indent=1, sort_keys=False)
        except ValueError:
            pass
    if cfg["html_whitespace"] and ("html" in ct or not ct):
        text = re.sub(r">\s+<", ">\n<", text)
        text = "\n".join(line.strip() for line in text.splitlines() if line.strip())
    return text


def _cookie_names(meta, cfg):
    names = []
    for sc in meta.get("set_cookie", []):
        name = sc.split("=", 1)[0].strip()
        if name in cfg["ignore_cookies"]:
            continue
        names.append(cfg["cookie_aliases"].get(name, name))
    return sorted(set(names))


def _header(meta, name):
    vals = [v for k, v in meta["headers"] if k == name]
    return ", ".join(vals) if vals else None


def _norm_location(value, meta, cfg, case_id, used):
    if value is None:
        return None
    if cfg["location_strip_origin"]:
        p = urllib.parse.urlsplit(value)
        value = urllib.parse.urlunsplit(("", "", p.path, p.query, p.fragment)) if p.scheme else value
        if not value.startswith("/"):  # relative Location: resolve against request path
            req = urllib.parse.urlsplit(meta["request"]["url"])
            value = urllib.parse.urljoin(req.path, value)
    return _apply_rules(value, "location", cfg, case_id, used)


def _norm_ct(value):
    if value is None:
        return None, None
    mime = value.split(";")[0].strip().lower()
    return mime, _charset_of(value)


def _load_capture(root):
    with open(os.path.join(root, "manifest.json"), encoding="utf-8") as fh:
        return json.load(fh)


def _load_step(root, cid, n):
    base = os.path.join(root, cid, "step-%02d" % n)
    with open(base + ".json", encoding="utf-8") as fh:
        meta = json.load(fh)
    with open(base + ".body", "rb") as fh:
        body = fh.read()
    return meta, body


def diff_step(a_root, b_root, cid, n, cfg, used):
    am, ab = _load_step(a_root, cid, n)
    bm, bb = _load_step(b_root, cid, n)
    findings = []
    if am["status"] != bm["status"]:
        findings.append({"kind": "status", "a": am["status"], "b": bm["status"]})
    for h in cfg["compare_headers"]:
        av, bv = _header(am, h), _header(bm, h)
        if h == "location":
            av, bv = _norm_location(av, am, cfg, cid, used), _norm_location(bv, bm, cfg, cid, used)
        elif h == "content-type":
            (amime, acs), (bmime, bcs) = _norm_ct(av), _norm_ct(bv)
            if amime != bmime:
                findings.append({"kind": "header:content-type", "a": av, "b": bv})
            if cfg["compare_charset"] and (acs or "") != (bcs or ""):
                findings.append({"kind": "charset", "a": acs, "b": bcs,
                                 "note": "Body is compared after decoding each side with its own charset."})
            continue
        else:
            av = _apply_rules(av, "header", cfg, cid, used) if av else av
            bv = _apply_rules(bv, "header", cfg, cid, used) if bv else bv
        if av != bv:
            findings.append({"kind": "header:" + h, "a": av, "b": bv})
    ac, bc = _cookie_names(am, cfg), _cookie_names(bm, cfg)
    if ac != bc:
        findings.append({"kind": "cookies-set", "a": ac, "b": bc})
    ct_a, ct_b = _header(am, "content-type"), _header(bm, "content-type")
    at = _norm_body(_decode(ab, am.get("charset"), cfg), ct_a, cfg, cid, used)
    bt = _norm_body(_decode(bb, bm.get("charset"), cfg), ct_b, cfg, cid, used)
    if at != bt:
        lines = list(difflib.unified_diff(at.splitlines(), bt.splitlines(), "source", "target", lineterm="", n=2))
        findings.append({"kind": "body", "diff": lines[: cfg["max_diff_lines"]],
                         "truncated": len(lines) > cfg["max_diff_lines"]})
    return findings


def diff(args):
    cfg = load_normalize(args.normalize)
    a, b = _load_capture(args.a), _load_capture(args.b)
    used = set()
    results = {}
    for cid in sorted(set(a["cases"]) | set(b["cases"])):
        ac, bc = a["cases"].get(cid), b["cases"].get(cid)
        if ac is None or bc is None:
            results[cid] = {"verdict": "MISSING", "detail": "only in %s" % ("source" if bc is None else "target")}
            continue
        if ac.get("skipped") or bc.get("skipped"):
            results[cid] = {"verdict": "SKIPPED", "detail": ac.get("skipped") or bc.get("skipped")}
            continue
        a_err = any("error" in s for s in ac["steps"])
        b_err = any("error" in s for s in bc["steps"])
        if a_err or b_err or len(ac["steps"]) != len(bc["steps"]):
            results[cid] = {"verdict": "ERROR", "detail": "request errors or step count differs"}
            continue
        steps = {}
        for s in ac["steps"]:
            f = diff_step(args.a, args.b, cid, s["step"], cfg, used)
            if f:
                steps[s["step"]] = f
        results[cid] = {"verdict": "DIFF" if steps else "MATCH", "steps": steps}
    unused = [r["pattern"] for r in cfg["rules"] if r["pattern"] not in used]
    summary = {k: sum(1 for r in results.values() if r["verdict"] == k)
               for k in ("MATCH", "DIFF", "ERROR", "MISSING", "SKIPPED")}
    out = {"source": a, "target": b, "summary": summary, "unused_rules": unused, "results": results}
    for side in ("source", "target"):
        out[side] = {k: out[side][k] for k in ("base_url", "label", "captured_at")}
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(out, fh, ensure_ascii=False, indent=2)
    report = render_report(out, args)
    if args.report:
        with open(args.report, "w", encoding="utf-8") as fh:
            fh.write(report)
        print("wrote %s" % args.report)
    else:
        sys.stdout.write(report)
    print("MATCH %(MATCH)d  DIFF %(DIFF)d  ERROR %(ERROR)d  MISSING %(MISSING)d  SKIPPED %(SKIPPED)d" % summary,
          file=sys.stderr)
    return 0 if summary["DIFF"] == summary["ERROR"] == summary["MISSING"] == 0 else 1


def render_report(out, args):
    s = out["summary"]
    L = ["# HTTP parity diff", "",
         "| | Source (A) | Target (B) |", "|---|---|---|",
         "| Base URL | %s | %s |" % (out["source"]["base_url"], out["target"]["base_url"]),
         "| Label | %s | %s |" % (out["source"].get("label") or "", out["target"].get("label") or ""),
         "| Captured | %s | %s |" % (out["source"]["captured_at"], out["target"]["captured_at"]), "",
         "**MATCH %d · DIFF %d · ERROR %d · MISSING %d · SKIPPED %d**" %
         (s["MATCH"], s["DIFF"], s["ERROR"], s["MISSING"], s["SKIPPED"]), "",
         "This report shows *raw* differences only. Classify each one in PARITY_REPORT.md as "
         "EXPECTED_IMPLEMENTATION_DIFFERENCE / APPROVED_BEHAVIOR_CHANGE / REGRESSION / INCONCLUSIVE.", ""]
    if out["unused_rules"]:
        L += ["Normalization rules that matched nothing (remove them or fix the pattern): " +
              ", ".join("`%s`" % p for p in out["unused_rules"]), ""]
    L += ["| Case | Result | Differences |", "|---|---|---|"]
    for cid, r in out["results"].items():
        kinds = ""
        if r.get("steps"):
            kinds = "; ".join("step %s: %s" % (n, ", ".join(f["kind"] for f in fs)) for n, fs in r["steps"].items())
        L.append("| `%s` | %s | %s |" % (cid, r["verdict"], kinds or r.get("detail", "")))
    for cid, r in out["results"].items():
        if not r.get("steps"):
            continue
        L += ["", "## %s" % cid]
        for n, fs in r["steps"].items():
            L.append("")
            L.append("### step %s" % n)
            for f in fs:
                if f["kind"] == "body":
                    L += ["", "Body differs:", "", "```diff"] + f["diff"] + \
                         (["… (truncated)"] if f["truncated"] else []) + ["```"]
                else:
                    L.append("- **%s**: source `%s` → target `%s`%s" %
                             (f["kind"], f["a"], f["b"], (" — " + f["note"]) if f.get("note") else ""))
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("capture", help="run cases against one system")
    c.add_argument("--cases", required=True)
    c.add_argument("--base-url", required=True)
    c.add_argument("--out", required=True)
    c.add_argument("--label", default="", help="e.g. 'source php5.6 run1'")
    c.add_argument("--timeout", type=float, default=30)
    c.add_argument("--only", nargs="*", help="case ids to run")
    c.add_argument("--request-charset", help="charset for form/query encoding on this system (e.g. cp874 for a "
                   "TIS-620 legacy site, utf-8 for the target); overrides cases.json")
    d = sub.add_parser("diff", help="compare two captures")
    d.add_argument("a", help="source capture dir")
    d.add_argument("b", help="target capture dir (or a second source run)")
    d.add_argument("--normalize", help="normalize.json")
    d.add_argument("--report", help="Markdown report path (default stdout)")
    d.add_argument("--json", help="machine-readable results path")
    args = ap.parse_args(argv)
    try:
        return capture(args) if args.cmd == "capture" else diff(args)
    except (OSError, ValueError, KeyError) as e:
        print("error: %s" % e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
