# Classic ASP (VBScript, ADO, IIS) — migration hazards

Classic ASP runs only on Windows/IIS, so plan early how to execute it for the baseline (see `../behavior-parity-testing/references/running-legacy-locally.md`). Also inventory every `Server.CreateObject` call. Custom COM DLLs are black boxes whose behavior can only be observed, not read.

## 1. Variants and comparison
- Every variable is a `Variant`, and its subtype (Empty, Null, Integer, Long, Double, Currency, String, Date, Boolean) decides how operators behave. Comparing a numeric subtype with a string that looks numeric can compare numerically or as text depending on the subtypes involved. Treat each such comparison as something to test, not reason about.
- `Empty` ≠ `Null` ≠ `Nothing` ≠ `""`. An uninitialized variable is Empty, which equals both `0` and `""`. A DB NULL is Null, and **any comparison with Null yields Null** (treated as false in `If`). `IsNull`, `IsEmpty` and `Len(x & "")` idioms are everywhere.
- Null propagation: `Null + 1` is Null, but `Null & "x"` is `"x"`. With strings, `+` concatenates when both are strings and adds when one is numeric.
- `True` is `-1`. `CInt(True) = -1`, and booleans stored in Access are -1/0. Target code that checks `== 1` breaks.

## 2. Numbers
- **`Round()` uses banker's rounding (half to even):** `Round(2.5) = 2`, `Round(3.5) = 4`, `Round(0.125, 2) = 0.12`. `CInt` and `CLng` also round half to even. Most targets round half away from zero by default. **Test every money calculation with .5 boundaries.**
- `Int()` floors toward negative infinity (`Int(-2.5) = -3`), while `Fix()` truncates toward zero (`Fix(-2.5) = -2`).
- `Integer` is 16-bit: `CInt(40000)` raises overflow, which under `On Error Resume Next` gets silently skipped. `Long` is 32-bit. `Currency` is fixed-point with 4 decimal places.
- `FormatNumber`, `FormatCurrency` and `CDbl("1,234.5")` depend on the session locale (`Session.LCID` / `Response.LCID`).
- `\` is integer division (it rounds its operands first, banker's style), and `Mod` also rounds its operands first.

## 3. Errors
- `On Error Resume Next` makes every following error silent until `On Error GoTo 0`. The page keeps running with half-set state, and **that partial behavior is the current behavior**. Map which blocks run under it, and which `If Err.Number <> 0` checks exist.
- Unhandled errors produce an IIS 500 page whose content depends on the IIS configuration.

## 4. Strings, arrays, dates
- `Dim a(5)` has **6** elements (0..5). `UBound` is inclusive. `ReDim Preserve` resizes only the last dimension.
- `Mid`, `InStr` and `Left` are 1-based. `InStr` returns 0 when nothing is found.
- `CDate`, `IsDate`, `FormatDateTime` and `Now` depend on the locale (LCID) and the server's local time. `IsDate` accepts many formats. With the Thai LCID (1054), date display and parsing may use Buddhist-era years; see `thai-locale.md`.
- `DateAdd("m", 1, #1/31/2024#)` gives Feb 29 (clamped). Check the target's month arithmetic against that.
- `Session.CodePage`, `Response.CodePage`, `<%@ CODEPAGE=874 %>` and `Response.Charset` decide how form input and output are encoded. Thai sites often use 874 (windows-874).

## 5. Request, response, session
- `Request("x")` with no collection searches **QueryString, Form, Cookies, ClientCertificate, ServerVariables, in that order**. A cookie named like a form field can override it.
- `Request.Form("x")` with several values returns `"a, b"`, comma-joined.
- `Response.Redirect` sends a 302 and ends the response. `Response.End` stops execution. `Response.Buffer` controls whether output can be cleared.
- Sessions are in-process: lost on app pool recycle, serialized per session (requests take turns), and timing out after `Session.Timeout` (default 20 minutes). The cookie is `ASPSESSIONIDxxxxxxxx`, with a random suffix per app/worker. **They cannot be shared with a new system**; plan a handoff (see `web-cutover.md`).
- `Application("x")` with `Application.Lock` is global mutable state shared by all users.
- `global.asa`: `Application_OnStart`, `Session_OnStart` and `Session_OnEnd` hold hidden initialization and cleanup logic.
- IIS URLs are **case-insensitive**: `/Report.asp` and `/report.asp` are the same page. Linux-hosted targets are case-sensitive.

## 6. Includes and structure
- `<!--#include file="..."-->` (relative) and `<!--#include virtual="..."-->` (from the site root) are textual includes processed before execution. Includes inside `If` blocks are still always included.
- Functions in includes share one global scope, so name collisions resolve silently.
- `Option Explicit` is often missing, so typos silently create new Empty variables.

## 7. ADO and databases
- `rs("col")` returns a Variant, and a NULL column comes back as Null (see section 1). `rs.EOF` / `rs.BOF` loops; `rs.RecordCount` is -1 for forward-only cursors.
- SQL is built by concatenation, often with `Replace(x, "'", "''")`. Port the semantics, not the injection holes.
- **Access / Jet (`.mdb`)**: `LIKE` wildcards are `*` and `?`, date literals look like `#1/31/2024#`, it has `IIf`, `Nz` and `Format()` in SQL, booleans are -1/0, and string comparison is case-insensitive. Moving to another DB changes query results.
- SQL Server: implicit transactions are off, `SET NOCOUNT` affects `RecordsAffected`, and collation decides case and accent sensitivity in comparisons.

## 8. Target-side traps
- .NET's `Math.Round` defaults to banker's rounding (matching VBScript), but `decimal.Round` and `MidpointRounding.AwayFromZero` do not. Java's and Go's defaults do not match VBScript. Pin the rule down with tests.
- .NET `th-TH` culture uses the Thai Buddhist calendar for formatting and parsing. Set the culture explicitly.
