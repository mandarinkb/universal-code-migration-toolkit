# HTTP golden-master workflow

Legacy web apps rarely have tests, and their behavior lives in what they send back over HTTP and what they write to the database. A golden master records exactly that, from the real running source, so the target can be compared against facts instead of against someone's reading of the code.

## Workflow

```
cases.json ──capture──▶ source-run1/ ─┐
           ──capture──▶ source-run2/ ─┴─diff──▶ determinism check  → write normalize.json
           ──capture──▶ target/      ────diff──▶ PARITY_HTTP.md    → classify in PARITY_REPORT.md
DB fixture reset before each capture; table snapshots after → table_diff.py
```

1. **Reset** the source DB to the fixture (`FIXTURES.md` says how), so every capture starts from the same state.
2. **Capture source twice:**
   ```bash
   python3 scripts/http_parity.py capture --cases baseline/cases.json \
     --base-url http://localhost:8081 --out baseline/source-capture/run1 \
     --label "php5.6 fixture-v1" --request-charset cp874
   ```
   (reset the DB, then run it again into `run2`)
3. **Determinism check:** `diff run1 run2` with no normalize file. Every difference shows a nondeterministic value: timestamps, CSRF tokens, session IDs, generated IDs, "now" dates, random ordering. Write one rule per value in `normalize.json`, with a `reason`. Repeat until run1 and run2 match.
   - If the *ordering* of rows differs between runs, that is a source nondeterminism (SQL without `ORDER BY`). Don't normalize it away silently. Record it as a rule finding, and agree with the owner what order the target should produce.
4. **Snapshot tables** after stateful cases (see `table_diff.py --help` for dump commands). Use one directory per case, e.g. `db-after/<case-id>/<table>.tsv`.
5. **Target:** reset the DB, capture with the same `cases.json` and the target's own `--request-charset`, then snapshot the tables.
6. **Diff:**
   ```bash
   python3 scripts/http_parity.py diff baseline/source-capture/run1 parity/target-capture \
     --normalize baseline/normalize.json --report parity/PARITY_HTTP.md --json parity/parity_http.json
   python3 scripts/table_diff.py baseline/db-after/CASE parity/db-after/CASE \
     --key id --src-encoding cp874 --report parity/TABLES_CASE.md
   ```
7. **Classify** every raw difference in `PARITY_REPORT.md`. The scripts only find differences; deciding whether a difference is a regression is your job, with evidence.

## cases.json

```json
{
  "defaults": {
    "request_charset": "utf-8",
    "headers": {"User-Agent": "parity-test", "Accept-Language": "th"},
    "vars": {"base_user": "tester1"}
  },
  "cases": [
    {
      "id": "BR-007-discount-boundary-1000",
      "rule_ids": ["BR-007"],
      "description": "Order of exactly 1000.00 gets the 5% discount (>= not >)",
      "status": "CONFIRMED",
      "steps": [
        {"method": "GET",  "path": "/login.php", "extract": {"csrf": "name=\"csrf\" value=\"(\\w+)\""}},
        {"method": "POST", "path": "/login.php", "form": {"user": "{{base_user}}", "pass": "x", "csrf": "{{csrf}}"}},
        {"method": "POST", "path": "/order.php", "form": {"item[]": ["A1", "B2"], "qty[]": ["1", "0"], "note": "ทดสอบ"}},
        {"method": "GET",  "path": "/order_view.php", "query": {"id": "{{order_id}}"}}
      ]
    },
    {"id": "BR-012-sends-invoice-email", "skip": "needs mail sandbox; tracked in REMAINING_GAPS", "steps": []}
  ]
}
```

- `id`: `[A-Za-z0-9_.-]`, stable, and starting with the rule ID makes traceability free.
- Step fields: `method`, `path`, `query`, `form` (list values repeat the key), `json`, `body` / `body_base64`, `headers`, and `extract` (`{var: regex}` with group 1 captured from the response body, for use as `{{var}}` in later steps).
- Every case runs with a fresh cookie jar, so the steps of one case share a session like one browser tab does.
- Redirects are not followed. A step that gets a 302 records it, and the next step is written explicitly.
- `--request-charset` must match the page charset **of the system being captured**, because that is how a browser would encode the form. A TIS-620 legacy site gets `cp874`, and a UTF-8 target gets `utf-8`.
- `skip` keeps a case visible in reports as SKIPPED, so it is never forgotten silently.

Coverage: each rule in `BUSINESS_RULE_TEST_MATRIX.md` gets at least one case, and each hazard from the stack file that the feature touches gets one (boundary values, `"0"` vs empty, .xx5 rounding, Thai text, Feb 29, repeated params, missing checkbox, oversize input, wrong permissions, double submit).

## normalize.json

```json
{
  "default_charset": "utf-8",
  "html_whitespace": true,
  "compare_headers": ["content-type", "location", "content-disposition"],
  "compare_charset": true,
  "cookie_aliases": {"PHPSESSID": "SESSION", "SESSION_ID": "SESSION"},
  "ignore_cookies": [],
  "location_strip_origin": true,
  "rules": [
    {"scope": "body", "pattern": "name=\"csrf\" value=\"\\w+\"", "replace": "name=\"csrf\" value=\"<CSRF>\"",
     "reason": "random per request (determinism check run1 vs run2)"},
    {"scope": "body", "pattern": "Generated at \\d{2}:\\d{2}:\\d{2}", "replace": "Generated at <TIME>",
     "reason": "wall clock"},
    {"scope": "body", "pattern": "order_id=\\d+", "replace": "order_id=<ID>", "cases": ["BR-007-discount-boundary-1000"],
     "reason": "auto-increment differs because fixture DB sequence differs; IDs compared in table_diff instead"}
  ]
}
```

- `scope`: `body`, `location` or `header`. `cases` limits a rule to the listed case IDs.
- **Every rule needs a `reason`, or the script refuses to run.** The diff report lists rules that matched nothing, so that stale rules get noticed.
- `html_whitespace` collapses whitespace between tags and trims lines. Turn it off for `<pre>`, plain text or fixed-width outputs.
- JSON bodies are compared after parsing, so key order inside objects still counts. If clients don't care about key order, say so in the report.
- `compare_charset`: a TIS-620 → UTF-8 switch shows up on every step. Once that switch is an approved change, set this to `false` and record it as `APPROVED_BEHAVIOR_CHANGE`. Bodies are always compared *after* decoding, so the Thai text itself is still checked.
- Never normalize business values (amounts, statuses, names, dates the user entered, messages). If a diff can only be made to go away by normalizing such a value, it is a REGRESSION or an approved change, not noise.

## What the scripts don't do

They don't decide verdicts, they don't run JavaScript (for AJAX-heavy pages, capture the XHR endpoints as their own cases), and they don't observe emails, files or queues. For those, use a sandbox (Mailpit for SMTP, a temp directory for files) and compare what lands there.
