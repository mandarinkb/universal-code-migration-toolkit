# PHP 4 / 5 / early 7 — migration hazards

Each item is a place where a straightforward port gives different observable results. For every item, check whether the feature uses it (grep, then read), record the evidence, and turn it into a baseline case. Version matters: confirm the exact PHP version and the production `php.ini` (ask for `phpinfo()` output or the ini file), because many behaviors below are ini-controlled.

## Contents
1. Comparison and truthiness
2. Numbers
3. Strings and encoding
4. Arrays
5. Request input
6. Output, errors and headers
7. Sessions
8. Database access
9. Dates and time
10. Dynamic code and includes
11. Stored formats and crypto
12. Target-side traps

## 1. Comparison and truthiness
- `==` is loose. Before PHP 8, `0 == "abc"` is **true**, `"1e3" == "1000"` is true, `"abc" == 0` is true, `null == false` and `"" == null` are true. PHP 8 changed string-to-number comparison, so the *version* determines the result.
- `switch` uses loose comparison. `switch ("0") { case false: ... }` matches.
- `in_array($x, $arr)` and `array_search` are loose unless the third argument is `true`. A permission check such as `in_array($role, $allowed)` can accept `0`.
- Falsy values: `false`, `0`, `0.0`, `"0"`, `""`, `null`, `[]`. **`"0"` is falsy**, so `if ($qty)` treats a quantity of "0" as missing. `empty("0")` is true.
- `isset($a['k'])` is false when the value is `null`. `array_key_exists` is true.

## 2. Numbers
- Integer size depends on the platform: 32-bit on old Windows builds and 32-bit Linux. Overflow silently becomes a float (`PHP_INT_MAX + 1` is a float). IDs and money held in cents can lose precision.
- Numeric strings coerce silently: `"12abc" + 1 === 13` (a notice in 7.x, a warning in 8), `(int)"abc" === 0`, `intval("0x1A") === 0`, and `intval("012") === 12`. Literal `012` in code is octal (10).
- `round()` rounds half away from zero, with pre-rounding that hides some binary-float errors: `round(2.675, 2)` gives `2.68` in PHP, but plain IEEE rounding in many other languages gives `2.67`. `number_format()` rounds the same way. **Test money rounding with .xx5 values.**
- `floor`, `ceil` and `round` return float, and `json_encode(1.0)` gives `1.0` or `1` depending on version and `serialize_precision`.
- Float-to-string uses `precision` (default 14): `echo 0.1 + 0.2` prints `0.3`. Many targets print `0.30000000000000004`.
- Division `/` returns a float unless it divides exactly. `intdiv` exists only from 7.0. `%` truncates toward zero.

## 3. Strings and encoding
- Strings are bytes. `strlen`, `substr`, `strtoupper`, `str_pad` and `wordwrap` work on bytes, so on UTF-8 Thai (3 bytes per character) `substr($name, 0, 10)` can cut a character in half, and that broken output is what users have been seeing. On TIS-620 data, bytes and characters line up one to one. Check whether `mbstring.func_overload` is set in the ini, because it silently swaps in the `mb_*` versions.
- **`htmlspecialchars` / `htmlentities` default charset** was ISO-8859-1 before 5.4 and UTF-8 from 5.4 on. On 5.4+ with TIS-620 data and no charset argument, invalid UTF-8 input **returns an empty string**. Pages that "lost" text after an upgrade often come from this.
- `strtolower` and `ucfirst` depend on locale before PHP 8.2, via `setlocale`.
- `addslashes`, `magic_quotes_gpc` (≤5.3) and `stripslashes` patterns: data stored while magic_quotes was on may contain literal backslashes (`O\'Brien`) in the DB. The new system must read and write those exactly as they are, unless a data cleanup is approved.
- `sprintf('%s', $float)` and string interpolation of floats follow `precision`.
- See `thai-locale.md` for charset declarations, `default_charset` and DB connection charset.

## 4. Arrays
- A PHP array is an ordered hash map. Insertion order is preserved and observable: in `foreach`, in `json_encode`, and in HTML option lists.
- Key coercion: `"1"` becomes int `1`, `"01"` stays a string, `true` becomes `1`, `null` becomes `""`, and floats are truncated. `$a["1"]` and `$a[1]` are the same element.
- `json_encode` produces a JSON **list** only for keys `0..n-1` in order. Otherwise it produces an object, so `array_filter` without `array_values` changes the JSON shape.
- `sort`, `usort` and friends are **not stable** before PHP 8.0. Equal elements may come out in an order that callers rely on by accident. Capture it.
- Default `sort` flags compare loosely across types. `sort(["10", "9", "abc"])` gives version-specific results.
- `foreach ($a as &$v)` without `unset($v)` corrupts the last element in a later loop. That bug may already be baked into the outputs.

## 5. Request input
- `register_globals` (on by default before 4.2, removed in 5.4) means `?admin=1` can set `$admin`. Find every variable that is read without being assigned.
- `$_REQUEST` merges GET, POST and COOKIE in the order set by `request_order` / `variables_order`, so which value wins when a key appears twice depends on the ini.
- Field names: dots and spaces in input names become underscores (`user.name` turns into `$_POST['user_name']`). `name[]` and `name[key]` build arrays. `max_input_vars` (default 1000, from 5.3.9) **silently drops** extra fields on large forms.
- Unchecked checkboxes are not sent at all. Code often relies on `isset`.
- `extract($_POST)` or `extract($row)` creates variables from input or DB columns and can overwrite existing ones.
- `$_SERVER['PHP_SELF']`, `REQUEST_URI` and `SCRIPT_NAME` differ under rewrites. Links built from them change when routing changes.

## 6. Output, errors and headers
- With `display_errors=On` in production, notices and warnings are **part of the HTML**, and sometimes inside JSON or CSV output. Decide with the owner whether that is observable behavior to keep (usually not; record it as an approved change).
- The `@` operator suppresses errors, so a failed `@mysql_query` simply continues with `false`.
- Output before `header()` triggers "headers already sent". With `output_buffering` on in the ini it works, and without it the redirect fails. The same code behaves differently depending on configuration.
- `exit` / `die` inside included files ends the whole request, so later output (footers, logging) never happens.
- A `?>` followed by whitespace at the end of an include emits whitespace, which breaks file downloads and JSON. It may already be present in the outputs.
- `header("Location: x")` without `exit` keeps executing the rest of the script, including DB writes.

## 7. Sessions
- File-based sessions **lock per session ID**, so concurrent requests from the same user are serialized. AJAX-heavy pages may depend on that ordering, and a lock-free target introduces races.
- The stored format is `php` serialize (`session.serialize_handler`). If the new system has to read legacy sessions during cutover, it needs a parser for that format.
- The cookie is named `PHPSESSID` (or `session.name`). `session.gc_maxlifetime` and `session.cookie_lifetime` define logout behavior.
- `session_regenerate_id` is often missing, which is a security hole. Don't port it; record closing it as an expected difference.

## 8. Database access
- `mysql_*` (removed in 7.0) and `mysqli` without prepared statements return **every value as a string**, including INT, DECIMAL and NULL (as `null`). Arithmetic then relies on coercion. A typed target driver returns int, decimal and NULL, so the comparisons from section 1 change meaning.
- SQL is built by string concatenation and escaped with `addslashes` or `mysql_real_escape_string`. Port the *query semantics*, not the injection holes. Parameterized queries are the expected difference.
- The connection charset (`SET NAMES`, `mysql_set_charset`, or the server default) decides which bytes get stored. See `thai-locale.md`.
- **MySQL 5.x non-strict `sql_mode`** silently truncates long strings, turns invalid dates into `0000-00-00`, and turns bad numbers into `0`. A target running in strict mode raises errors instead. Record the production `sql_mode` and either match it or treat every such case as an approved change.
- **MyISAM tables have no transactions.** `BEGIN … ROLLBACK` does nothing on them. Partial writes on failure are the real current behavior.
- `mysql_insert_id()`, `LAST_INSERT_ID()` and `mysql_affected_rows()`: note that "affected" counts only rows that actually changed.
- `0000-00-00` and `0000-00-00 00:00:00` values exist, and most target drivers fail to parse them.

## 9. Dates and time
- `date.timezone` unset means the server timezone (with a warning from 5.3). Confirm what production uses.
- `strtotime` is very lenient: `strtotime("2024-02-30")` rolls over to March 1, and `strtotime("next monday")` is relative to now. A strict target parser rejects input the old one accepted.
- `mktime` and `date` normalize overflow: month 13 becomes January of the next year, and day 0 is the last day of the previous month. Code often relies on this to get "the last day of the month".
- `date('W')` is the ISO week, while `date('Y')` and `date('o')` differ at year boundaries.
- Thai Buddhist-era years in input or output: see `thai-locale.md`.

## 10. Dynamic code and includes
- `include` / `require` resolve through `include_path` and the **current working directory**. Dynamic includes such as `include $_GET['page'] . '.php'` are a router, and also a file-inclusion hole.
- Variable variables (`$$name`), `call_user_func($str)`, `$obj->$method()`, `eval`, `create_function` and `preg_replace` with the `/e` modifier (≤5.4) all hide call targets from grep. Search for them explicitly.
- `__autoload` and early autoloaders map class names to file paths.
- Global state: `global $db;` and `$GLOBALS`, set in included config files.

## 11. Stored formats and crypto
- `serialize()` blobs in DB columns or caches. The target needs a reader, or a migration.
- Passwords stored as `md5($pw)`, `md5($salt.$pw)`, `crypt()` or `sha1`. The target must **verify the legacy hashes** (and ideally rehash on login). It must not lock users out.
- `rand()` / `mt_rand()` with a fixed `srand` seed gives reproducible sequences somewhere. Check before changing the RNG.
- `mail()` with hand-built headers: encoding and line endings of outgoing email are observable.

## 12. Target-side traps
- PCRE (`preg_*`) features such as backreferences, lookbehind and possessive quantifiers do not exist in Go's RE2 `regexp`. Each `preg_*` pattern needs checking and sometimes a rewrite.
- Money in `float64` / `double` on the target reproduces neither PHP's rounding nor correct decimal results. Pick a decimal type and pin down the rounding rule against the baseline.
- JSON: PHP emits `[]` for empty arrays that callers may expect as `{}`, and escapes `/` and non-ASCII characters by default (`ส`) unless flags say otherwise. Compare the bytes when clients parse strictly.
