# JSP / Servlets / Struts 1 / early Java EE — migration hazards

Confirm the JDK, the servlet container and its version (Tomcat 5/6/7, WebLogic, WebSphere, JBoss), the Struts version, and container-specific settings (`server.xml`, `web.xml`, `context.xml`). Container config changes behavior as much as code does.

## 1. Request encoding (most common Thai bug)
- `request.getParameter` decodes POST bodies as **ISO-8859-1** unless `request.setCharacterEncoding(...)` is called **before the first parameter read**. That is usually done in a servlet filter, so check the filter order in `web.xml`.
- GET query strings are decoded by the container: Tomcat before 8 uses `URIEncoding` on the Connector (default ISO-8859-1), and Tomcat 8+ defaults to UTF-8. The same code yields different strings on different containers.
- A common legacy workaround is `new String(param.getBytes("ISO-8859-1"), "TIS-620")` (or `"UTF-8"`) in code. The target must reproduce the *result*, not the hack.
- `<%@ page pageEncoding="..." contentType="text/html; charset=..." %>`: pageEncoding is the source file encoding, and contentType is what gets sent to the browser. They may differ.
- `.properties` files load as ISO-8859-1 through `Properties.load(InputStream)`, so Thai messages appear as `ส…` escapes (native2ascii) or as mojibake if someone saved them as raw UTF-8.

## 2. Struts 1 specifics
- `struts-config.xml` maps `*.do` paths to Actions, ActionForms and forwards. That file is the real route table.
- **ActionForm population uses Commons BeanUtils, which silently converts unparseable input to `0`** for primitive and wrapper numeric fields (default converters), and `""` to `0`. "Invalid number" and "zero" look the same to the Action. Capture both cases in the baseline.
- `reset()` runs before population. Unchecked checkboxes only clear if `reset()` sets them to false.
- ActionForms with `scope="session"` keep values across requests and pages.
- Validation in `validation.xml` / `validator-rules.xml` runs only when `validate="true"` is set on the mapping. Check each one.
- `ActionErrors` / `ActionMessages` text comes from `ApplicationResources*.properties` by locale.
- Tokens (`saveToken` / `isTokenValid`) give double-submit protection. That is behavior to keep.

## 3. JSP
- Scriptlets (`<% %>`) carry business logic inside views. Every JSP is analysis scope.
- `<%@ include file %>` is static, inlined at translation time with a shared scope. `<jsp:include page>` is dynamic and runs separately.
- EL (`${}`) turns null into an empty string and does lenient coercion. JSTL `fmt:formatNumber` and `fmt:formatDate` depend on the request or JVM locale.
- Implicit objects and scopes (page, request, session, application) carry state between pages.

## 4. Java semantics that bite
- **JDBC `rs.getInt` / `getLong` / `getDouble` return `0` for SQL NULL.** Only `rs.wasNull()` tells them apart. Legacy code that never calls it treats NULL as 0, and the target must do the same where that is observable.
- `java.util.Date` / `Calendar`: months are 0-based, `SimpleDateFormat` is lenient by default (`2024-02-30` becomes Mar 1) and not thread-safe (shared static instances give corrupted dates under load, which may show in logs). The default timezone is the JVM's.
- **`Calendar.getInstance()` with a default locale of `th_TH` returns a `BuddhistCalendar`**, so years come out as 2567 and so on. `SimpleDateFormat` with a Thai locale formats Buddhist years too. Check the JVM's `-Duser.language` / `-Duser.country` flags and every place that passes `new Locale("th", "TH")`. See `thai-locale.md`.
- `double` for money. `BigDecimal.equals` compares scale (`2.0` ≠ `2.00`) while `compareTo` does not. `new BigDecimal(0.1)` is not 0.1, and `BigDecimal.ROUND_HALF_UP` vs `HALF_EVEN` must be matched.
- Integer overflow wraps silently (`int`). `Integer == Integer` compares references, which is true only for cached values from -128 to 127.
- `HashMap` iteration order is unspecified. If it leaks into output (JSON, HTML lists), capture it and decide with the owner.
- `String.toUpperCase()` / `toLowerCase()` and `String.format` use the default locale.
- Swallowed exceptions (`catch (Exception e) {}`) and `e.printStackTrace()` hide partial failures. That is current behavior.

## 5. Sessions, transactions, infrastructure
- `HttpSession` with the `JSESSIONID` cookie, or `;jsessionid=` URL rewriting when cookies are off, which shows up in links. In clusters, session attributes must be Serializable, and sticky sessions may be hiding race conditions.
- JDBC `autoCommit` defaults to true. Explicit transactions may span several DAO calls through a shared Connection held in a ThreadLocal or a request attribute.
- JNDI DataSources, EJB 2 session beans and `ejb-jar.xml` are part of the call graph.
- Container-managed security (`<security-constraint>` in `web.xml`, `request.isUserInRole`, JAAS realms) carries authorization rules outside the code.
- A modern Java target uses `jakarta.*` instead of `javax.*` (Jakarta EE 9+ / Spring Boot 3), which is a mechanical change. Behavior differences come from the newer libraries' defaults (Jackson null handling, Bean Validation, Hibernate flush modes).
