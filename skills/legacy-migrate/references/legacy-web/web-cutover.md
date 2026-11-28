# Web compatibility while old and new run side by side

Legacy web migrations almost always run both systems at once behind one hostname, moving one feature (one set of URLs) at a time. Users, bookmarks, scripts and partner systems treat these things as contracts, even though nobody wrote them down. Inventory them in phase 02, design for them in phase 06, and verify them in phases 09 and 10.

## 1. URLs
- Keep paths, including extensions: `/report.php?id=5` must keep working. Either the target serves that exact path, or the reverse proxy rewrites it. A redirect is a behavior change, because POSTs, scripts and SEO all see it.
- Query parameter names, their case, repeated parameters (`id=1&id=2`) and array syntax (`id[]=1`).
- **Case sensitivity**: IIS (Classic ASP, ASP.NET) URLs are case-insensitive, while Linux servers and most routers are case-sensitive. Search access logs for mixed-case requests.
- Trailing slashes, `index.php` / `default.asp` defaults, and the 404 behavior and content of unknown URLs.

## 2. Forms and responses
- Form field names, hidden fields, the absence of unchecked checkboxes, `multipart` uploads (field names, max size, allowed types), and the charset of submissions (see `thai-locale.md`).
- Redirect status (302 vs 303 vs 301), `Location` absolute vs relative, and redirect-after-POST patterns.
- Error presentation: validation messages (their wording may be parsed by scripts or tested by QA), status codes on errors (legacy pages often return 200 for errors).
- Content-Type and charset headers, download headers (`Content-Disposition` filename encoding for Thai filenames), and caching headers.
- Machine-consumed outputs: AJAX endpoints returning HTML fragments or JSON, CSV/Excel exports, fixed-width files. Compare these byte for byte where the consumers are strict.

## 3. Cookies and sessions
The hardest part. Legacy session cookies are `PHPSESSID`, `ASPSESSIONIDxxxx` or `JSESSIONID`, and the session data lives in a format and store the new system can't read by default.

| Option | Works when | Cost / risk |
|---|---|---|
| **Shared session store**: the target reads the legacy session (e.g. PHP session files or a Redis handler, parsing PHP `serialize` format) | PHP, or Java with an external store | Couples the target to the legacy format until cutover ends |
| **Handoff token**: the legacy app issues a short-lived signed token, and the target exchanges it for its own session | Any stack, including Classic ASP in-proc sessions | Needs a small change in the legacy app (approval), plus replay protection |
| **Shared auth, separate state**: both apps validate one auth cookie (signed JWT or shared secret), and per-feature state is not shared | Features that don't share session state | Requires moving the login itself first |
| **Migrate session-coupled features together** | A small cluster of pages sharing session keys | Larger migration units |

Choose from the dependency map: the session keys each feature reads and writes decide which features have to move together. Also keep cookie name, path, domain, `Secure` / `HttpOnly` / `SameSite` and lifetime compatible, or record each change.

## 4. Routing and rollout
- A reverse proxy (nginx, Apache, IIS ARR, a cloud load balancer) routes migrated paths to the target and everything else to the legacy app. Route per feature, and keep the routing table in version control.
- Rollback means flipping the routes back, which works only while the target writes data the legacy app can still read (encoding, NULL vs empty, enum values, `serialize` formats).
- Shadow traffic: shadow **reads** only. Never send copies of writes, emails, payments or file uploads to both systems.
- Watch status-code rates, latency and error logs per migrated route, and compare them with the legacy baseline from access logs.
