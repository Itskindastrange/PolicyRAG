# UAE Payroll Automation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Three n8n workflows automating UAE payroll end-to-end: timesheet intake + AI validation, salary calculation + WPS SIF generation, payslip/report distribution.

**Architecture:** Google Sheets (one doc, 6 tabs) is the data layer. WF-A is event-driven (webhook), WF-B and WF-C are manually triggered batch runs. Groq does extraction/validation. PDF payslips generated in a Code node via pdfkit. WhatsApp mocked with webhooks/HTTP calls; email real via SMTP.

**Tech Stack:** n8n 2.25.7 (Docker, local), Google Sheets, Groq (Llama), pdfkit, SMTP. Workflow JSONs authored by hand (same pattern as `workflow4-fixed.json`) and imported via `n8n import:workflow` CLI.

**Spec:** `docs/superpowers/specs/2026-06-12-uae-payroll-automation-design.md`

**Existing credentials (n8n):** Google Sheets `sU4xDJDYwc0k4N2l`, Groq `QRUdbfrCBd8Qugku`, SMTP `dyxFQDGxdETQtF68`.

---

## Conventions used in this plan

- Workflow JSONs live at repo root: `payroll-wfa.json`, `payroll-wfb.json`, `payroll-wfc.json`.
- Test scripts live in `payroll/tests/`, seed CSVs in `payroll/seed/`.
- Import command (after copying file into the mounted volume `~/.n8n`):
  ```bash
  cp payroll-wfa.json ~/.n8n/ && docker exec n8n n8n import:workflow --input=/home/node/.n8n/payroll-wfa.json
  ```
- "Activate" means toggling the workflow active in the n8n UI at http://localhost:5678 (webhook workflows need activation; manual-trigger workflows are run from the editor).
- n8n tests are behavioral, not unit tests: each task ships a bash script that fires requests / checks sheet state and asserts on responses. Run scripts from repo root.

---

### Task 1: Docker environment + pdfkit

**Files:**
- Modify: `n8n-guide.md` (Docker run command section — add env var)

- [ ] **Step 1: Recreate the n8n container with the new env var**

```bash
docker stop n8n && docker rm n8n
docker run -d --name n8n --restart unless-stopped \
  -p 5678:5678 \
  -v ~/.n8n:/home/node/.n8n \
  -e WEBHOOK_SECRET=your-secret-here \
  -e N8N_BLOCK_ENV_ACCESS_IN_NODE=false \
  -e NODE_FUNCTION_ALLOW_EXTERNAL=pdfkit \
  n8nio/n8n
```

Data persists via the `~/.n8n` volume — existing workflows/credentials survive.

- [ ] **Step 2: Install pdfkit inside the container**

```bash
docker exec -u node n8n sh -c "cd /home/node/.n8n && npm init -y >/dev/null 2>&1; npm install pdfkit"
```

Installing under `/home/node/.n8n` puts it on the mounted volume, so it survives container recreation. n8n's Code node resolves external modules via NODE_PATH; if resolution fails at Task 7, fall back to `docker exec -u root n8n npm install -g pdfkit` (must re-run after every container recreate — document it).

- [ ] **Step 3: Verify pdfkit loads in a Code node**

In n8n UI, create a throwaway workflow with one Code node:

```javascript
const PDFDocument = require('pdfkit');
return [{ json: { ok: typeof PDFDocument === 'function' } }];
```

Run: expect output `{ "ok": true }`. Delete throwaway workflow.

- [ ] **Step 4: Update Docker command in n8n-guide.md and commit**

```bash
git add n8n-guide.md && git commit -m "docs: add NODE_FUNCTION_ALLOW_EXTERNAL=pdfkit to Docker run command"
```

---

### Task 2: Google Sheets data layer + seed data

**Files:**
- Create: `payroll/seed/EmployeeMaster.csv`
- Create: `payroll/seed/Attendance.csv` (pre-validated rows for testing WF-B before WF-A exists)
- Create: `payroll/seed/headers.md` (header rows for the empty tabs)

- [ ] **Step 1: Write EmployeeMaster.csv**

8 fictional employees, 2 client accounts (ACME-FM, GULFCO). All data fake. IBANs follow UAE format `AE` + 21 digits (checksum not required for demo).

```csv
employee_id,name,email,phone,labour_card_no,iban,agent_id,basic_salary,housing_allowance,transport_allowance,client_account
EMP001,Rajesh Kumar,emp001@example.com,+971500000001,12345678901001,AE070331234567890123456,033000001,3000,800,400,ACME-FM
EMP002,Maria Santos,emp002@example.com,+971500000002,12345678901002,AE070331234567890123457,033000001,3500,800,400,ACME-FM
EMP003,Ahmed Hassan,emp003@example.com,+971500000003,12345678901003,AE070331234567890123458,033000001,2800,600,400,ACME-FM
EMP004,John Mwangi,emp004@example.com,+971500000004,12345678901004,AE070331234567890123459,033000001,2500,600,300,ACME-FM
EMP005,Li Wei,emp005@example.com,+971500000005,12345678901005,AE070331234567890123460,033000002,4200,1000,500,GULFCO
EMP006,Fatima Noor,emp006@example.com,+971500000006,12345678901006,AE070331234567890123461,033000002,3800,1000,500,GULFCO
EMP007,Carlos Reyes,emp007@example.com,+971500000007,12345678901007,AE070331234567890123462,033000002,3200,800,400,GULFCO
EMP008,Ivan Petrov,emp008@example.com,+971500000008,12345678901008,AE070331234567890123463,033000002,2900,800,400,GULFCO
```

For payslip-delivery tests, set one or two `email` values to a real inbox you control before testing WF-C.

- [ ] **Step 2: Write Attendance.csv (May 2026, pre-validated)**

Generate programmatically — 26 working days (May 1–31 minus Sundays, simplified) for EMP001–EMP007, 8h regular each day, plus OT: EMP001 has 2h OT on 5 days, EMP005 has 3h OT on 4 days (1 marked holiday OT). EMP008 has only 18 days (8 absence days — tests deduction path). Header:

```csv
employee_id,date,hours,ot_hours,ot_type,site
EMP001,2026-05-01,8,0,,SITE-A
EMP001,2026-05-02,8,2,regular,SITE-A
...
```

Write a small generator to produce it deterministically:

```bash
python3 - <<'EOF'
import csv, datetime
rows=[]
days=[datetime.date(2026,5,d) for d in range(1,32) if datetime.date(2026,5,d).weekday()!=6]
ot_emp1=set(list(range(0,10,2))[:5]); ot_emp5=set(list(range(1,9,2))[:4])
for emp in ['EMP001','EMP002','EMP003','EMP004','EMP005','EMP006','EMP007']:
    for i,d in enumerate(days):
        ot,ottype=0,''
        if emp=='EMP001' and i in ot_emp1: ot,ottype=2,'regular'
        if emp=='EMP005' and i in ot_emp5: ot,ottype=(3,'holiday') if i==1 else (3,'regular')
        rows.append([emp,d.isoformat(),8,ot,ottype,'SITE-A' if emp<'EMP005' else 'SITE-B'])
for i,d in enumerate(days[:18]):
    rows.append(['EMP008',d.isoformat(),8,0,'','SITE-B'])
with open('payroll/seed/Attendance.csv','w',newline='') as f:
    w=csv.writer(f); w.writerow(['employee_id','date','hours','ot_hours','ot_type','site']); w.writerows(rows)
print(f"{len(rows)} rows")
EOF
```

Expected: `200 rows` (7×26 + 18).

- [ ] **Step 3: Write headers.md for the remaining tabs**

```markdown
# Tab headers (paste as row 1 of each empty tab)

AttendanceRaw: received_at | supervisor_phone | payload | status
Attendance:    employee_id | date | hours | ot_hours | ot_type | site
Exceptions:    flagged_at | employee_id | reason | severity | raw | resolved
Payroll:       month | employee_id | name | client_account | basic | allowances | ot_pay | deductions | gross | net | days_worked | days_absent
OliveEntry:    month | employee_code | employee_name | basic | housing | transport | overtime_amount | absence_deduction | net_pay
```

- [ ] **Step 4: USER ACTION — create the Google Sheets doc**

User creates a new Google Sheets document named `Payroll Demo`, creates the 6 tabs (`EmployeeMaster`, `AttendanceRaw`, `Attendance`, `Exceptions`, `Payroll`, `OliveEntry`), imports the two CSVs into their tabs (File → Import → Upload → Replace current sheet), pastes headers into the empty tabs, shares it with the same Google account the n8n credential uses, and reports the **document ID** back. All subsequent tasks need this ID — record it here: `PAYROLL_DOC_ID = ___`.

- [ ] **Step 5: Commit seed files**

```bash
git add payroll/seed/ && git commit -m "feat: add payroll demo seed data (fictional employees, May 2026 attendance)"
```

---

### Task 3: WF-A — Intake & Validation workflow JSON

**Files:**
- Create: `payroll-wfa.json`

Node graph:

```
Webhook (POST /payroll-intake)
  → If: Validate Webhook Secret ──(fail)→ Respond 401
  → Append AttendanceRaw
  → Groq Chat Model (extract + validate)
  → Code: Parse AI Output
  → If: Has Valid Rows ──(yes)→ Append Attendance (loop items)
  → If: Has Anomalies ──(yes)→ Append Exceptions → Send Alert Email
  → Respond 200 (summary)
```

- [ ] **Step 1: Author `payroll-wfa.json`**

Key node configurations (full JSON authored in the same style as `workflow4-fixed.json`):

**Webhook node:** `httpMethod: POST`, `path: payroll-intake`, `responseMode: responseNode`.

**Validate Webhook Secret (If node):** condition `={{ $json.headers['x-webhook-secret'] }}` equals `={{ $env.WEBHOOK_SECRET }}` — identical pattern to Workflow 4. False branch → **Respond Unauthorized** (Respond to Webhook, code 401, body `{"error":"unauthorized"}`).

**Append AttendanceRaw (Google Sheets):** operation `append`, document `PAYROLL_DOC_ID`, sheet `AttendanceRaw`, columns: `received_at: ={{ $now.toISO() }}`, `supervisor_phone: ={{ $json.body.from }}`, `payload: ={{ JSON.stringify($json.body) }}`, `status: received`.

**Groq Chat Model node:** model `llama-3.3-70b-versatile`, temperature 0. System prompt (exact text):

```
You are a payroll timesheet parser. Input: a message from a site supervisor containing attendance data (free text or structured), plus a JSON roster of valid employees.

Output STRICT JSON only, no markdown fences, with this schema:
{
  "valid_rows": [{"employee_id": "...", "date": "YYYY-MM-DD", "hours": <number>, "ot_hours": <number>, "ot_type": "regular"|"holiday"|"", "site": "..."}],
  "anomalies": [{"employee_id": "...", "reason": "...", "severity": "high"|"medium"|"low", "raw": "..."}]
}

Flag as anomalies (do NOT include in valid_rows):
- employee_id not present in the roster
- hours > 12 for a single day
- duplicate date for the same employee within this message
- rows with missing/unparseable date or hours
Severity: unknown employee = high; hours > 12 = high; duplicate = medium; unparseable = medium.
```

User message: `Roster: {{ JSON.stringify($('Read EmployeeMaster').all().map(i => i.json.employee_id)) }}\n\nMessage from {{ $json.body.from }}: {{ $json.body.text }}`

(Add a **Read EmployeeMaster** Google Sheets node before Groq to supply the roster.)

**Code: Parse AI Output:**

```javascript
const raw = $input.first().json.message?.content ?? $input.first().json.text ?? '';
let parsed;
try {
  parsed = JSON.parse(raw.replace(/^```json\s*|\s*```$/g, ''));
} catch (e) {
  // Groq returned garbage — route everything to anomalies, never drop silently
  parsed = { valid_rows: [], anomalies: [{ employee_id: 'PARSE_ERROR', reason: 'AI output unparseable: ' + e.message, severity: 'high', raw: raw.slice(0, 500) }] };
}
return [{ json: { valid_rows: parsed.valid_rows ?? [], anomalies: parsed.anomalies ?? [], n_valid: (parsed.valid_rows ?? []).length, n_anomalies: (parsed.anomalies ?? []).length } }];
```

**Append Attendance:** Split Out node on `valid_rows` → Google Sheets append to `Attendance` (one row per item, columns mapped 1:1). Runs only when `n_valid > 0` (If node).

**Append Exceptions:** Split Out on `anomalies` → append to `Exceptions` with `flagged_at: ={{ $now.toISO() }}`, `resolved: no`. Then **Send Alert Email** (SMTP credential): to `manager@yourcompany.com`, subject `=Payroll intake: {{ $json.n_anomalies }} anomalies flagged`, body lists reasons. Runs only when `n_anomalies > 0`.

**Respond 200:** body `={"accepted": {{ $('Code: Parse AI Output').first().json.n_valid }}, "anomalies": {{ $('Code: Parse AI Output').first().json.n_anomalies }}}`.

- [ ] **Step 2: Import and activate**

```bash
cp payroll-wfa.json ~/.n8n/ && docker exec n8n n8n import:workflow --input=/home/node/.n8n/payroll-wfa.json
```

Then activate in UI. Expected: import prints `Successfully imported 1 workflow.`

- [ ] **Step 3: Commit**

```bash
git add payroll-wfa.json && git commit -m "feat: add WF-A payroll intake & AI validation workflow"
```

---

### Task 4: WF-A test script

**Files:**
- Create: `payroll/tests/test-wfa.sh`

- [ ] **Step 1: Write the test script**

```bash
#!/usr/bin/env bash
# WF-A intake tests. Usage: ./test-wfa.sh <webhook-secret>
set -u
BASE=http://localhost:5678/webhook/payroll-intake
SECRET="${1:?usage: test-wfa.sh <secret>}"
pass=0; fail=0
check() { # name expected_substring actual
  if echo "$3" | grep -q "$2"; then echo "PASS: $1"; pass=$((pass+1)); else echo "FAIL: $1 — got: $3"; fail=$((fail+1)); fi
}

# 1. Missing secret → 401
r=$(curl -s -o /dev/null -w '%{http_code}' -X POST "$BASE" -H 'Content-Type: application/json' -d '{"from":"+971501112222","text":"x"}')
check "missing secret returns 401" "401" "$r"

# 2. Wrong secret → 401
r=$(curl -s -o /dev/null -w '%{http_code}' -X POST "$BASE" -H 'Content-Type: application/json' -H 'X-Webhook-Secret: wrong' -d '{"from":"+971501112222","text":"x"}')
check "wrong secret returns 401" "401" "$r"

# 3. Clean structured timesheet → accepted rows, 0 anomalies
r=$(curl -s -X POST "$BASE" -H 'Content-Type: application/json' -H "X-Webhook-Secret: $SECRET" \
  -d '{"from":"+971501112222","text":"Site A attendance 2026-06-01: EMP001 8h, EMP002 8h plus 2h overtime, EMP003 8h"}')
check "clean timesheet accepted" '"accepted": *3' "$r"
check "clean timesheet no anomalies" '"anomalies": *0' "$r"

# 4. Unknown employee → anomaly
r=$(curl -s -X POST "$BASE" -H 'Content-Type: application/json' -H "X-Webhook-Secret: $SECRET" \
  -d '{"from":"+971501112222","text":"2026-06-02: EMP999 worked 8h"}')
check "unknown employee flagged" '"anomalies": *1' "$r"

# 5. Excessive hours → anomaly
r=$(curl -s -X POST "$BASE" -H 'Content-Type: application/json' -H "X-Webhook-Secret: $SECRET" \
  -d '{"from":"+971501112222","text":"2026-06-03: EMP004 worked 16 hours"}')
check "16h shift flagged" '"anomalies": *1' "$r"

# 6. Free-text messy message → still parsed
r=$(curl -s -X POST "$BASE" -H 'Content-Type: application/json' -H "X-Webhook-Secret: $SECRET" \
  -d '{"from":"+971501112222","text":"salam, yesterday 2026-06-04 emp005 and emp006 both did full 8 hrs, emp005 stayed 3 extra hours"}')
check "free text parsed" '"accepted": *2' "$r"

echo; echo "$pass passed, $fail failed"; exit $fail
```

- [ ] **Step 2: Run it**

```bash
chmod +x payroll/tests/test-wfa.sh && ./payroll/tests/test-wfa.sh your-secret-here
```

Expected: `6+ passed, 0 failed` (test 6 may need prompt tuning — LLM extraction from messy text; iterate on system prompt if it fails, that is the point of the test). Also manually verify in Sheets: `AttendanceRaw` has 4+ rows, `Attendance` has new rows, `Exceptions` has 2 rows, alert email arrived.

- [ ] **Step 3: Commit**

```bash
git add payroll/tests/test-wfa.sh && git commit -m "test: add WF-A intake test suite"
```

---

### Task 5: WF-B — Payroll Run + WPS SIF workflow JSON

**Files:**
- Create: `payroll-wfb.json`

Node graph:

```
Manual Trigger (pinned input: {month: "2026-05"})
  → Read Exceptions → Code: Exceptions Guard ──(unresolved found & no override)→ Stop and Error
  → Read Attendance + Read EmployeeMaster
  → Code: Calculate Payroll
  → Append Payroll (per employee)
  → Code: Build SIF File (binary output)
  → Send SIF Email (attachment)
  → Append OliveEntry (per employee)
```

- [ ] **Step 1: Author `payroll-wfb.json`**

**Manual Trigger** with a **Set node** right after: `month = 2026-05`, `override_exceptions = false` (edit these two fields per run).

**Exceptions Guard (Code node)** after reading `Exceptions` sheet:

```javascript
const month = $('Set Run Params').first().json.month;
const override = $('Set Run Params').first().json.override_exceptions === true || $('Set Run Params').first().json.override_exceptions === 'true';
const unresolved = $input.all().filter(i =>
  i.json.resolved !== 'yes' && String(i.json.flagged_at ?? '').startsWith(month)
);
if (unresolved.length > 0 && !override) {
  throw new Error(`Blocked: ${unresolved.length} unresolved exceptions for ${month}. Resolve them in the Exceptions tab or set override_exceptions=true.`);
}
return [{ json: { guard: 'passed', unresolved: unresolved.length } }];
```

**Calculate Payroll (Code node)** — receives Attendance and EmployeeMaster via two Read nodes (`Read Attendance`, `Read EmployeeMaster`):

```javascript
const month = $('Set Run Params').first().json.month;          // "2026-05"
const att = $('Read Attendance').all().map(i => i.json).filter(r => String(r.date).startsWith(month));
const emps = $('Read EmployeeMaster').all().map(i => i.json);
const DAYS_IN_MONTH = 30;                                       // UAE convention for daily rate
const WORKING_DAYS = 26;                                        // expected working days this month

const out = [];
for (const e of emps) {
  const rows = att.filter(r => r.employee_id === e.employee_id);
  if (rows.length === 0) continue;                              // no attendance → not in this run
  const basic = Number(e.basic_salary);
  const allowances = Number(e.housing_allowance) + Number(e.transport_allowance);
  const hourlyRate = basic / DAYS_IN_MONTH / 8;
  const dailyRate = basic / DAYS_IN_MONTH;

  let otPay = 0;
  for (const r of rows) {
    const ot = Number(r.ot_hours) || 0;
    if (ot > 0) otPay += hourlyRate * ot * (r.ot_type === 'holiday' ? 1.5 : 1.25);
  }
  const daysWorked = rows.length;
  const daysAbsent = Math.max(0, WORKING_DAYS - daysWorked);
  const deductions = dailyRate * daysAbsent;
  const gross = basic + allowances;
  const net = gross + otPay - deductions;

  out.push({ json: {
    month, employee_id: e.employee_id, name: e.name, client_account: e.client_account,
    basic: basic.toFixed(2), allowances: allowances.toFixed(2),
    ot_pay: otPay.toFixed(2), deductions: deductions.toFixed(2),
    gross: gross.toFixed(2), net: net.toFixed(2),
    days_worked: daysWorked, days_absent: daysAbsent,
    // carried through for SIF
    labour_card_no: e.labour_card_no, iban: e.iban, agent_id: e.agent_id,
  }});
}
return out;
```

**Append Payroll:** Google Sheets append, `Payroll` tab, mapped 1:1 (excluding the SIF-only fields).

**Build SIF File (Code node):**

```javascript
// UAE WPS SIF: EDR rows first, SCR control row LAST (classic MOHRE spec).
// Filename: {13-digit employer ID}{YYMMDD}{HHMMSS}.sif (25 chars + ext).
const EMPLOYER_ID = '1234567890123';                            // demo MOHRE establishment ID
const EMPLOYER_BANK = '033000001';
const month = $('Set Run Params').first().json.month;           // "2026-05"
const [y, m] = month.split('-');
const payStart = `${y}-${m}-01`;
const payEnd = new Date(Number(y), Number(m), 0).toISOString().slice(0, 10); // last day of month
const now = new Date();
const pad = n => String(n).padStart(2, '0');

const rows = $input.all().map(i => i.json);
let total = 0;
const edrs = rows.map(r => {
  const fixed = Number(r.basic) + Number(r.allowances) - Number(r.deductions);
  const variable = Number(r.ot_pay);
  total += fixed + variable;
  return ['EDR', r.labour_card_no, r.agent_id, r.iban, payStart, payEnd,
          String(r.days_worked), fixed.toFixed(2), variable.toFixed(2), String(r.days_absent)].join(',');
});
const scr = ['SCR', EMPLOYER_ID, EMPLOYER_BANK,
  now.toISOString().slice(0, 10), pad(now.getHours()) + pad(now.getMinutes()),
  `${m}${y}`, String(edrs.length), total.toFixed(2), 'AED', ''].join(',');

const content = [...edrs, scr].join('\n');
const fname = `${EMPLOYER_ID}${String(y).slice(2)}${m}${pad(now.getDate())}${pad(now.getHours())}${pad(now.getMinutes())}${pad(now.getSeconds())}.sif`;
return [{
  json: { filename: fname, edr_count: edrs.length, total: total.toFixed(2) },
  binary: { data: { data: Buffer.from(content).toString('base64'), mimeType: 'text/plain', fileName: fname } },
}];
```

Note: demo uses a fictional employer ID; real deployment swaps in the client's MOHRE establishment ID and bank-specific column tweaks (banks vary slightly — validated against the client's bank portal).

**Send SIF Email:** SMTP, to `manager@yourcompany.com`, subject `=WPS SIF file — {{ $json.edr_count }} employees, AED {{ $json.total }}`, attach binary `data`.

**Append OliveEntry:** Split from Calculate Payroll output → append to `OliveEntry`: `employee_code: employee_id`, `employee_name: name`, `basic`, `housing/transport` (read from master via carried fields or re-map), `overtime_amount: ot_pay`, `absence_deduction: deductions`, `net_pay: net`.

- [ ] **Step 2: Import**

```bash
cp payroll-wfb.json ~/.n8n/ && docker exec n8n n8n import:workflow --input=/home/node/.n8n/payroll-wfb.json
```

- [ ] **Step 3: Commit**

```bash
git add payroll-wfb.json && git commit -m "feat: add WF-B payroll run + WPS SIF generation workflow"
```

---

### Task 6: WF-B test — calculation correctness + SIF structure

**Files:**
- Create: `payroll/tests/expected-payroll-2026-05.md` (hand-calculated expectations)
- Create: `payroll/tests/check-sif.sh`

- [ ] **Step 1: Hand-calculate expected values BEFORE running**

```markdown
# Expected payroll, May 2026 (26 working days)

EMP001: basic 3000, allow 1200. hourly = 3000/30/8 = 12.50
  OT: 5 days × 2h × 12.50 × 1.25 = 156.25
  net = 4200 + 156.25 = 4356.25

EMP005: basic 4200, allow 1500. hourly = 4200/30/8 = 17.50
  OT: 3 days × 3h × 17.50 × 1.25 = 196.88 (regular)
     + 1 day × 3h × 17.50 × 1.50 = 78.75 (holiday)
  net = 5700 + 275.63 = 5975.63

EMP008: basic 2900, allow 1200. daily = 2900/30 = 96.67
  absent 8 days → deduction 773.33
  net = 4100 − 773.33 = 3326.67

SIF: 8 EDR rows + 1 SCR last row. SCR field 8 = sum of EDR (fixed+variable), 2 decimal places.
```

- [ ] **Step 2: Test the exceptions guard first**

Add a fake unresolved exception row to `Exceptions` tab (flagged_at `2026-05-15T10:00:00`, resolved `no`). Run WF-B with `month=2026-05`, `override_exceptions=false`. Expected: run FAILS with `Blocked: 1 unresolved exceptions`. Then set the row's `resolved=yes` and re-run. Expected: run proceeds.

- [ ] **Step 3: Run WF-B and verify against expectations**

Run from UI with `month=2026-05`. Then:
- `Payroll` tab: 8 rows, EMP001 net `4356.25`, EMP005 net `5975.63`, EMP008 net `3326.67` (±0.01 rounding)
- Email arrived with `.sif` attachment

- [ ] **Step 4: Verify SIF structure with check-sif.sh**

```bash
#!/usr/bin/env bash
# Usage: ./check-sif.sh <downloaded.sif>
set -u
F="${1:?usage: check-sif.sh <file.sif>}"
pass=0; fail=0
ck(){ if [ "$2" = "$3" ]; then echo "PASS: $1"; pass=$((pass+1)); else echo "FAIL: $1 (want $2 got $3)"; fail=$((fail+1)); fi }

ck "EDR row count" "8" "$(grep -c '^EDR,' "$F")"
ck "SCR is last line" "SCR" "$(tail -1 "$F" | cut -d, -f1)"
ck "SCR count field matches EDRs" "$(grep -c '^EDR,' "$F")" "$(tail -1 "$F" | cut -d, -f7)"
edr_sum=$(grep '^EDR,' "$F" | awk -F, '{s += $8 + $9} END {printf "%.2f", s}')
ck "SCR total = sum of EDR amounts" "$edr_sum" "$(tail -1 "$F" | cut -d, -f8)"
ck "currency is AED" "AED" "$(tail -1 "$F" | cut -d, -f9)"
fn=$(basename "$F" .sif)
ck "filename is 25 chars" "25" "${#fn}"
ck "labour card IDs are 14 digits" "8" "$(grep -c '^EDR,[0-9]\{14\},' "$F")"

echo; echo "$pass passed, $fail failed"; exit $fail
```

Run: `chmod +x payroll/tests/check-sif.sh && ./payroll/tests/check-sif.sh ~/Downloads/<file>.sif`
Expected: `7 passed, 0 failed`.

- [ ] **Step 5: Verify OliveEntry tab**

8 rows, columns match the Olive manual-entry layout, net_pay matches Payroll tab.

- [ ] **Step 6: Commit**

```bash
git add payroll/tests/ && git commit -m "test: add WF-B payroll calculation expectations + SIF structure checks"
```

---

### Task 7: WF-C — Distribution & Reports workflow JSON

**Files:**
- Create: `payroll-wfc.json`

Node graph:

```
Manual Trigger (Set: month)
  → Read Payroll (filter month) + Read EmployeeMaster (for emails/phones)
  → Code: Merge + Prepare Payslips
  → Loop: per employee
      → Code: Generate PDF Payslip (pdfkit)
      → Send Payslip Email (PDF attached)
      → HTTP Request: Mock WhatsApp send
  → Code: Build Summary Report
  → Send Summary Email
  → Append Summary to Payroll sheet (or separate row block)
```

- [ ] **Step 1: Author `payroll-wfc.json`**

**Code: Merge + Prepare Payslips:**

```javascript
const month = $('Set Run Params').first().json.month;
const pay = $('Read Payroll').all().map(i => i.json).filter(r => r.month === month);
const emps = Object.fromEntries($('Read EmployeeMaster').all().map(i => [i.json.employee_id, i.json]));
return pay.map(p => ({ json: { ...p, email: emps[p.employee_id]?.email, phone: emps[p.employee_id]?.phone } }));
```

**Code: Generate PDF Payslip** (mode: run once per item):

```javascript
const PDFDocument = require('pdfkit');
const p = $input.item.json;

const doc = new PDFDocument({ size: 'A4', margin: 50 });
const chunks = [];
doc.on('data', c => chunks.push(c));
const done = new Promise(res => doc.on('end', res));

doc.fontSize(18).text('PAYSLIP', { align: 'center' });
doc.fontSize(10).text(`Month: ${p.month}`, { align: 'center' }).moveDown(2);
doc.fontSize(12).text(`Employee: ${p.name} (${p.employee_id})`);
doc.text(`Client account: ${p.client_account}`).moveDown();

const line = (label, val) => { doc.text(label, 50, doc.y, { continued: true, width: 300 }); doc.text(`AED ${val}`, { align: 'right' }); };
line('Basic salary', p.basic);
line('Allowances', p.allowances);
line('Overtime', p.ot_pay);
line('Deductions (absence)', `-${p.deductions}`);
doc.moveDown().fontSize(14);
line('NET PAY', p.net);
doc.fontSize(8).moveDown(2).text('Generated automatically. Demo document — fictional data.', { align: 'center' });
doc.end();
await done;

const buf = Buffer.concat(chunks);
return [{ json: { ...p }, binary: { payslip: { data: buf.toString('base64'), mimeType: 'application/pdf', fileName: `payslip-${p.employee_id}-${p.month}.pdf` } } }];
```

**Send Payslip Email:** SMTP, to `={{ $json.email }}`, subject `=Your payslip — {{ $json.month }}`, short plain body, attach binary `payslip`.

**Mock WhatsApp send (HTTP Request):** POST to `https://httpbin.org/post` (stand-in for WhatsApp Business API) with body `{"to": "={{ $json.phone }}", "type": "document", "caption": "Payslip {{ $json.month }}"}`. `onError: continueRegularOutput` — mock endpoint failure must not block email delivery. In production this node is swapped for the Meta Cloud API node; that swap is the documented upgrade path.

**Code: Build Summary Report** (after the loop, runs once):

```javascript
const rows = $('Code: Merge + Prepare Payslips').all().map(i => i.json);
const byClient = {};
for (const r of rows) {
  byClient[r.client_account] ??= { headcount: 0, gross: 0, ot: 0, net: 0 };
  const c = byClient[r.client_account];
  c.headcount++; c.gross += +r.gross; c.ot += +r.ot_pay; c.net += +r.net;
}
const month = rows[0]?.month;
let html = `<h2>Payroll summary — ${month}</h2><table border=1 cellpadding=6><tr><th>Client</th><th>Headcount</th><th>Gross</th><th>OT</th><th>Net total</th></tr>`;
for (const [client, c] of Object.entries(byClient)) {
  html += `<tr><td>${client}</td><td>${c.headcount}</td><td>${c.gross.toFixed(2)}</td><td>${c.ot.toFixed(2)}</td><td>${c.net.toFixed(2)}</td></tr>`;
}
html += `</table><p>Total payout: AED ${rows.reduce((s, r) => s + +r.net, 0).toFixed(2)} across ${rows.length} employees.</p>`;
return [{ json: { html, month } }];
```

**Send Summary Email:** SMTP, to `manager@yourcompany.com`, subject `=Payroll summary {{ $json.month }}`, HTML body from `html`.

- [ ] **Step 2: Import**

```bash
cp payroll-wfc.json ~/.n8n/ && docker exec n8n n8n import:workflow --input=/home/node/.n8n/payroll-wfc.json
```

- [ ] **Step 3: Commit**

```bash
git add payroll-wfc.json && git commit -m "feat: add WF-C payslip distribution + summary report workflow"
```

---

### Task 8: WF-C test

**Files:**
- Modify: `payroll/seed/EmployeeMaster.csv` reference — point EMP001 email at a real inbox in the Sheets doc (not in the committed CSV)

- [ ] **Step 1: Point one employee at a real inbox**

In the Sheets `EmployeeMaster` tab (NOT the committed CSV), set EMP001's email to an inbox you control.

- [ ] **Step 2: Run WF-C for 2026-05 and verify**

- EMP001 inbox: email with PDF attachment; PDF opens, shows correct net `4356.25`
- n8n execution log: 8 payslip iterations, 8 mock-WhatsApp POSTs returned 200
- Manager inbox: summary email — 2 client rows (ACME-FM headcount 4, GULFCO headcount 4), total = sum of Payroll tab nets

- [ ] **Step 3: Failure-path check**

Temporarily blank EMP002's email in the sheet, re-run. Expected: EMP002 email node errors but run continues for others IF email node has `onError: continueRegularOutput`; if it halts, add that setting to the payslip email node only (per-employee delivery failure must not block the rest) and re-run. Restore the email after.

---

### Task 9: End-to-end run + documentation

**Files:**
- Modify: `n8n-guide.md`

- [ ] **Step 1: Full-cycle E2E**

1. Clear `Attendance`, `Exceptions`, `Payroll`, `OliveEntry` data rows (keep headers). Re-import seed `Attendance` rows? NO — feed everything through WF-A this time: send 3–4 webhook messages covering June 2026 attendance for all 8 employees, including one anomaly message.
2. Resolve the anomaly in `Exceptions` (set resolved=yes).
3. Run WF-B for `2026-06`, validate SIF with `check-sif.sh`.
4. Run WF-C for `2026-06`, verify payslip + summary.

Expected: complete cycle works without manual data edits beyond exception resolution (which is by design).

- [ ] **Step 2: Document in n8n-guide.md**

New section "Project 5: UAE Payroll Automation (3 workflows)" covering: architecture diagram (text), the 6-tab data layer, node-by-node config for all three workflows, the salary calc formulas with the UAE-law rationale (30-day daily rate, 1.25×/1.5× OT), SIF format reference (EDR/SCR field tables + SCR-last gotcha + filename rule), pdfkit setup (env var + npm install + the persistence caveat), all test scripts and how to run them, the production swap list (mock WhatsApp → Meta Cloud API, demo employer ID → real MOHRE ID, httpbin → real endpoint), lessons learned. PII-free.

- [ ] **Step 3: Final commit**

```bash
git add n8n-guide.md payroll/ && git commit -m "docs: document UAE payroll automation project (3 workflows, WPS SIF, pdfkit payslips)"
```
