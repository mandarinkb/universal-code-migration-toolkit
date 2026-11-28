# Thai text, encodings, dates and sorting

Read this for any system that stores, accepts or displays Thai, whatever the stack. These problems cause **silent data corruption**: everything looks fine in tests that use only English data.

## Contents
1. Encodings
2. Finding out what you actually have
3. Common broken states and what they look like
4. Coexistence: old and new writing the same DB
5. Converting the data (only with approval)
6. Length and validation
7. Sorting and searching
8. Buddhist-era years
9. Other locale points

## 1. Encodings
| Name | Bytes per Thai char | Notes |
|---|---|---|
| TIS-620 | 1 | Thai in 0xA1–0xFB. National standard. |
| ISO-8859-11 | 1 | TIS-620 plus NBSP at 0xA0. |
| windows-874 (cp874) | 1 | TIS-620 plus 0x80–0x9F punctuation (€, …, smart quotes ‘ ’ “ ”). Text pasted from Word into a TIS-620 page often contains these. |
| UTF-8 | 3 | Thai block U+0E00–U+0E7F, so bytes begin `E0 B8` or `E0 B9`. |

Decoding windows-874 bytes as TIS-620 turns smart quotes into errors or `?`. Use **cp874** as the decoder unless you have shown that the 0x80–0x9F bytes never occur.

## 2. Finding out what you actually have
Check each layer separately. Any one of them can differ from the others:
1. **Source files**: run `scripts/detect_encoding.py <src>`. Thai string literals in TIS-620 files are bytes that the code prints as they are.
2. **Pages**: the HTTP `Content-Type` charset, `<meta charset>` / `http-equiv`, PHP `default_charset`, ASP `CODEPAGE` / `Response.Charset`, and JSP `contentType`.
3. **Form submission**: browsers encode form fields in the page's charset. A TIS-620 page posts TIS-620 bytes.
4. **DB connection**: `SET NAMES`, `mysql_set_charset`, `characterEncoding=` in the JDBC URL, or the server's `character_set_client` default.
5. **DB storage**: `SHOW CREATE TABLE` gives the column charset and collation.
6. **Actual bytes**: `SELECT col, HEX(col) FROM t WHERE col <> '' LIMIT 5`. This is the only layer that settles the question.
   - `CA C7 D1 CA B4 D5` = "สวัสดี" stored as TIS-620 bytes
   - `E0 B8 AA E0 B8 A7 …` = "สวัสดี" stored as UTF-8 bytes
   - `C3 A0 C2 B8 C2 AA …` = UTF-8 that was double-encoded on the way in

## 3. Common broken states and what they look like
| State | How it happened | How it looks in a UTF-8 tool |
|---|---|---|
| **TIS-620 bytes in a `latin1` column** (very common) | TIS-620 page → latin1 connection → latin1 column. MySQL stores the bytes unchanged. The old app reads them back the same way, so it works. | `ÊÇÑÊ´Õ` for "สวัสดี" |
| UTF-8 bytes in a `latin1` column | UTF-8 page with a latin1 connection | `à¸ªà¸§à¸±à¸ªà¸”à¸µ` |
| Double-encoded UTF-8 in a `utf8` column | UTF-8 bytes sent over a latin1 connection into a utf8 column | Same `à¸…` pattern, but stored as genuine UTF-8 characters |
| Mixed | The app changed charset at some point, so older rows use one encoding and newer rows another | Some rows readable, others not. Check by date range. |

The legacy app "works" because every layer is wrong in the same consistent way. Changing any one layer (a new driver that defaults to utf8mb4, a new page charset) breaks it.

## 4. Coexistence: old and new writing the same DB
When the legacy app and the target share the database during cutover, which is the normal case, **the target must write the same bytes the legacy app writes**. Options:
- **The target reads and writes raw bytes and transcodes in the application**: open the connection as `latin1` or binary, decode cp874 on read, encode cp874 on write. Characters with no cp874 equivalent (emoji, other scripts) must be rejected or replaced, so define which.
- **Fix the data first** (section 5), then point both apps at utf8mb4. This only works if the legacy app can also be switched to UTF-8 at the same time, which usually means touching the source. That needs approval.
- **Never** let the new app write UTF-8 into columns that the old app reads as TIS-620. Check this explicitly in the parity tests by reading rows written by the target through the legacy UI.

Other outputs also have an encoding contract: CSV and Excel exports (users' Excel may expect cp874, or UTF-8 **with BOM**), emails (`charset=` header plus the encoding of the body), PDFs (fonts with Thai glyphs, e.g. TH Sarabun), files sent to partners or banks (often fixed-width TIS-620). Record each one as a contract.

## 5. Converting the data (only with approval, on a copy first)
For TIS-620 bytes stored in a `latin1` column, go through binary so MySQL does not "convert" the bytes:
```sql
-- check first, on a copy
SELECT id, CONVERT(CAST(col AS BINARY) USING tis620) FROM t LIMIT 20;
-- then the column change, e.g.:
ALTER TABLE t MODIFY col VARBINARY(255);
ALTER TABLE t MODIFY col VARCHAR(255) CHARACTER SET tis620;
ALTER TABLE t MODIFY col VARCHAR(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```
Use `cp874` handling in the application layer if windows-874 punctuation is present, because MySQL's `tis620` charset does not map 0x80–0x9F the way cp874 does. Verify the result by comparing row counts, `CHAR_LENGTH` and a sample of rows read through the legacy UI. Watch index limits: older MySQL caps index keys at 767 bytes, so a `VARCHAR(255)` utf8mb4 index can fail.

## 6. Length and validation
- In TIS-620, bytes and characters are 1:1, so `strlen($name) <= 50` meant 50 characters. In UTF-8, the same `strlen` counts 3 bytes per Thai character. Port the *intended* limit, and confirm the column size still holds it.
- Thai has combining marks: vowels above and below, and tone marks (่ ้ ๊ ๋ ั ิ ี ึ ื ุ ู ็ ์). "สวัสดี" is 6 code points but is displayed as 4 columns. Decide which one a length rule means: bytes, code points, or displayed width. The legacy byte count is usually equal to the code point count.
- Thai digits (๐–๙) may appear in input. Check whether the legacy app accepted them as numbers.
- Validation regexes: `[ก-๙]` works on code points in UTF-8-aware engines, but on bytes in byte-oriented engines (PHP without the `/u` modifier, Perl without decoding).

## 7. Sorting and searching
- Correct Thai dictionary order is **not** byte or code point order. Leading vowels (เ แ โ ใ ไ) are sorted by the consonant that follows them, and tone marks are secondary. MySQL `tis620_thai_ci` implements this. `utf8mb4_unicode_ci` / `utf8mb4_0900_ai_ci` approximate it through ICU-like rules, and plain binary collation does not.
- If the legacy app sorts in SQL with `tis620_thai_ci`, or in PHP with a Thai `setlocale` + `strcoll`, then sorting in the application on the target (Go `sort.Strings`, Java `String.compareTo`) gives a different order. Use a collator (`golang.org/x/text/collate`, `java.text.Collator` with `th_TH`, ICU) or keep sorting in SQL. Capture sorted lists in the baseline.
- `LIKE '%คำ%'` searching depends on collation. `_ci` collations may also fold certain marks. Thai has no spaces between words, so full-text search needs a Thai tokenizer (ICU, or MySQL ngram). Legacy search behavior is usually a plain substring match.

## 8. Buddhist-era years (พ.ศ.)
BE = CE + 543 (2567 = 2024). Find out where BE appears:
- **Display and input formats**, such as `15/01/2567` in forms, reports and PDFs. Inputs may accept both BE and CE, and some apps guess from the size of the number (> 2400 means BE). Capture that rule.
- **Stored values.** BE years sometimes end up *inside DATE columns* (`2567-01-15`). That breaks a lot:
  - Day of the week is wrong (a 2567-01-15 date is computed as a Gregorian year 2567)
  - **Feb 29 rejects or shifts**: 2024 (BE 2567) is a leap year, but Gregorian year 2567 is not, so `2567-02-29` is invalid
  - Date arithmetic across systems is off by 543 years
- **Runtime defaults**: Java with the `th_TH` locale gives `BuddhistCalendar`, and .NET `th-TH` culture gives `ThaiBuddhistCalendar`. Classic ASP with LCID 1054 and some PHP Thai date helpers produce BE as well. A target with an English default locale silently switches to CE.
- Fiscal year: the Thai government fiscal year starts on October 1. Reports grouped by fiscal year need that rule written down as a business rule.

## 9. Other locale points
- Timezone: Asia/Bangkok, UTC+7, no daylight saving time. Legacy servers usually run on local time and store DATETIME without a zone. The target should keep the same convention for shared tables, or convert at the boundary. It should not "fix" one side quietly.
- Number formatting: `1,234.50`, and baht amounts in words (บาทถ้วน) on receipts and cheques. That is a business rule with its own edge cases (สิบเอ็ด, ยี่สิบ, ล้าน).
- Thai national ID checksum, phone formats and address structure: capture them as validation rules if present.
