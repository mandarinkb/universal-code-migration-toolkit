# คู่มือติดตั้งและใช้งาน Universal Code Migration Toolkit

## 1. ติดตั้ง

Skills ทุกตัวอ้างถึงกันด้วย path แบบ relative (`../behavior-parity-testing/...`) จึง **ต้องติดตั้งพร้อมกันทั้งชุด และวางไว้ในโฟลเดอร์เดียวกัน**

**ติดตั้งเฉพาะโปรเจกต์ (แนะนำ)**

```bash
cd /path/to/your-project
mkdir -p .claude/skills .claude/agents
cp -R /path/to/universal-code-migration-toolkit/skills/* .claude/skills/
cp -R /path/to/universal-code-migration-toolkit/agents/* .claude/agents/
```

**ติดตั้งให้ใช้ได้ทุกโปรเจกต์**

```bash
mkdir -p ~/.claude/skills ~/.claude/agents
cp -R /path/to/universal-code-migration-toolkit/skills/* ~/.claude/skills/
cp -R /path/to/universal-code-migration-toolkit/agents/* ~/.claude/agents/
```

โครงสร้างที่ควรได้:

```text
.claude/skills/
├── legacy-migrate/              ← จุดเริ่มต้น
├── behavior-parity-testing/
├── universal-code-analysis/
├── business-logic-extraction/
├── dependency-mapping/
├── target-architecture-design/
└── universal-language-migration/
```

สิ่งที่ต้องมีในเครื่อง:
- Python 3.8 ขึ้นไป (scripts ใช้แค่ standard library)
- ที่สำหรับรันระบบเก่าเพื่อเก็บ baseline ส่วนใหญ่ใช้ Docker บนเครื่อง x86 ส่วน Classic ASP ต้องใช้ Windows/IIS

## 2. เริ่มใช้งาน

เปิด Claude Code ที่ root ของโปรเจกต์ แล้วสั่งงานตามปกติ ไม่ต้อง copy prompt ไปวาง เช่น:

```text
ย้ายระบบ PHP 5 ในโฟลเดอร์ ./legacy ไปเป็น Go 1.23 ใช้ chi router
เริ่มจากหน้ารายงานก่อน
```

```text
แปลงระบบ ASP เก่าใน old-erp เป็น C# .NET 8
```

```text
ทำ migration ต่อจากที่ค้างไว้
```

Skill `legacy-migrate` จะทำงานดังนี้:
1. อ่าน `migration/STATUS.md` เพื่อดูว่าค้างอยู่ phase ไหน ถ้ายังไม่มีไฟล์นี้จะเริ่มจาก phase 00
2. ถามภาษาและ framework ปลายทาง ถ้าคุณยังไม่ได้บอก (skill จะไม่เลือกให้เอง)
3. ทำทีละ phase และหยุดขออนุมัติทุก gate เช่น business rules ที่กำกวม, architecture, แผนงาน และผล parity
4. บันทึกการอนุมัติทุกครั้งลงใน `STATUS.md`

ถ้าเป็นไฟล์หรือ script เล็ก ๆ ไฟล์เดียว skill จะเสนอ **lite track** ที่ใช้เอกสารแค่ 4 ไฟล์

## 3. สิ่งที่ toolkit ช่วยเรื่อง legacy web โดยเฉพาะ

| ไฟล์ | เนื้อหา |
|---|---|
| `php-legacy.md` | `==` แบบหลวม, `"0"` เป็น falsy, `round()`, `register_globals`, `magic_quotes`, `mysql_*` ที่คืนค่าเป็น string ทั้งหมด, MyISAM ที่ไม่มี transaction, `sql_mode` |
| `classic-asp.md` | `Round()` แบบ banker's rounding, `On Error Resume Next`, Null/Empty, `Request()` ที่ค้นหลายแหล่ง, Access/Jet SQL |
| `jsp-struts.md` | request encoding เป็น ISO-8859-1, BeanUtils ที่แปลงค่าผิดเป็น 0, `getInt` ที่คืน 0 เมื่อเป็น NULL, `BuddhistCalendar` |
| `perl-cgi.md` | context, `"0.0"` เป็น true, `param()` ใน list context, DBI ที่ไม่ raise error |
| `thai-locale.md` | **TIS-620 / windows-874 / ภาษาไทยที่เก็บใน latin1**, การเขียน DB ร่วมกันระหว่างระบบเก่าและใหม่, ความยาวตัวอักษร, การเรียงลำดับภาษาไทย, ปี พ.ศ. ที่อยู่ใน DATE column (เช่น 29 ก.พ.) |
| `database/db-logic-migration.md` | วิธีย้าย logic จาก stored procedure และ trigger มาไว้ในโค้ด: inventory, call graph, การตัดสินใจเรื่อง trigger, baseline ระดับ DB, cutover |
| `database/tsql.md`, `plsql.md`, `mysql.md`, `plpgsql.md` | กับดักของแต่ละ DB เช่น XACT_ABORT, Oracle มอง `''` เป็น NULL, `sql_mode` ที่ติดไปกับ routine, exception block ใน PostgreSQL ที่ rollback การเขียนในบล็อก |
| `web-cutover.md` | URL, form field, cookie, การใช้ session ร่วมกันระหว่างระบบเก่าและใหม่, การ route ผ่าน reverse proxy |

## 4. Scripts

```bash
# สแกนหา encoding ของ source (TIS-620, cp874, mojibake)
python3 .claude/skills/legacy-migrate/scripts/detect_encoding.py ./legacy --report migration/analysis/ENCODING_SCAN.md

# เก็บ behavior ของระบบเก่า (รัน 2 รอบเพื่อหาค่าที่เปลี่ยนทุกครั้ง)
python3 .claude/skills/behavior-parity-testing/scripts/http_parity.py capture \
  --cases cases.json --base-url http://localhost:8081 --out cap/source1 --request-charset cp874

# เก็บผลของระบบใหม่ แล้วเทียบกับระบบเก่า
python3 .claude/skills/behavior-parity-testing/scripts/http_parity.py capture \
  --cases cases.json --base-url http://localhost:8082 --out cap/target --request-charset utf-8
python3 .claude/skills/behavior-parity-testing/scripts/http_parity.py diff cap/source1 cap/target \
  --normalize normalize.json --report PARITY_HTTP.md

# เทียบข้อมูลใน DB (แยก NULL กับค่าว่างออกจากกัน)
python3 .claude/skills/behavior-parity-testing/scripts/table_diff.py db/source db/target --key id --src-encoding cp874
```

รูปแบบไฟล์ `cases.json` และ `normalize.json` อยู่ใน `behavior-parity-testing/references/http-golden-master.md`

ข้อเท็จจริงเรื่อง DB ที่ติด tag `[V-…]` ยังไม่ได้ทดสอบกับ DB จริง แผนทดสอบอยู่ที่ `tests/db-verification/DB_VERIFICATION_PLAN.md` ให้เปิด Claude Code ที่ root ของ repo แล้วสั่งว่า "อ่าน tests/db-verification/DB_VERIFICATION_PLAN.md แล้วทำตาม"

## 5. ข้อควรระวัง

- อย่าสั่งแปลงทั้งระบบในครั้งเดียว ให้ทำทีละ feature
- ห้ามแก้ source code เดิม
- ต้องเก็บ baseline จากระบบเก่าที่รันจริงก่อน implement
- ห้ามใช้ข้อมูลจริงที่มี PII หรือ secret เป็น fixture
- ห้ามเปลี่ยน DB schema, URL, cookie หรือ encoding โดยไม่ได้รับอนุมัติ
- ผล parity ที่ผ่านไม่ได้แปลว่าพร้อมขึ้น production โดยอัตโนมัติ
