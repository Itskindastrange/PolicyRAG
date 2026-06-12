# UAE Payroll Automation — Design Spec

**Date:** 2026-06-12
**Status:** Approved
**Purpose:** Demo + learning build replicating an Upwork job posting: end-to-end UAE payroll
automation for a manpower outsourcing company using n8n. Olive Payroll is the client's system
of record (no API assumed) — automation handles everything around it.

## Decisions (locked with user)

| Decision | Choice | Rationale |
| --- | --- | --- |
| WhatsApp channel | Mock via plain webhook (in and out) | Zero signup/cost; demo shows architecture; swap to Meta Cloud API later |
| AI provider | Groq (existing n8n credential `QRUdbfrCBd8Qugku`) | Already wired, free tier, sufficient for extraction/validation |
| Data store | Google Sheets, one doc, multi-tab | Existing credential; n8n-native; Excel intake simulated by sheet rows |
| Payslip channel | Real email via SMTP (existing credential); WhatsApp path mocked | Real delivery demo without WhatsApp Business setup |
| Payslip format | PDF generated inside n8n (community node, or Code node + pdfkit with `NODE_FUNCTION_ALLOW_EXTERNAL`) | No external API; payroll data stays local. Exact mechanism verified at implementation on n8n 2.25.7 |
| Architecture | 3 workflows by phase | Natural seams: event-driven intake / batch payroll run / post-approval distribution |

## Shared data layer

One Google Sheets document, six tabs:

| Tab | Purpose |
| --- | --- |
| `EmployeeMaster` | Employee ID, name, email, phone, labour card number, IBAN, bank agent ID, basic salary, housing allowance, transport allowance, client account |
| `AttendanceRaw` | Untouched intake dump — audit trail of every webhook payload |
| `Attendance` | Clean validated rows: employee ID, date, hours, OT hours, site |
| `Exceptions` | AI-flagged anomalies: reason, severity, raw payload, resolved flag |
| `Payroll` | Calculated run per employee per month: gross, OT pay, deductions, net |
| `OliveEntry` | Olive workaround — columns matching Olive's manual-entry screen, clean structured data ready to key in |

## WF-A: Intake & Validation

1. Webhook receives mock WhatsApp payload: supervisor phone, free-text or structured timesheet.
2. Webhook secret check (`X-Webhook-Secret` vs `$env.WEBHOOK_SECRET` — reuse Workflow 4 pattern; requires `N8N_BLOCK_ENV_ACCESS_IN_NODE=false`). 401 on mismatch.
3. Raw payload appended to `AttendanceRaw`.
4. Groq prompt extracts structured rows and flags anomalies:
   - employee not found in `EmployeeMaster`
   - missing days in the period
   - shift hours > 12
   - duplicate date for same employee
5. Valid rows append to `Attendance`; anomalies append to `Exceptions` and trigger an alert email to admin.
6. Respond 200 with processing summary (rows accepted, anomalies count).

## WF-B: Payroll Run + WPS

1. Manual trigger with month parameter.
2. Guard: refuse to run if `Exceptions` has unresolved rows for that month (configurable override flag).
3. Read `Attendance` + `EmployeeMaster`.
4. Code node calculates per UAE Labour Law:
   - gross = basic + housing + transport allowances
   - hourly rate = basic / 30 / 8
   - OT pay = hourly rate × OT hours × 1.25 (× 1.5 for night/holiday OT)
   - deductions = absence days × daily rate
   - net = gross + OT − deductions
5. Write results to `Payroll`.
6. Build WPS SIF file: EDR record per employee + SCR control record, AED currency, official
   filename convention. **Field order and format verified against current UAE Central Bank /
   MOHRE documentation via web search at implementation time — not from memory.**
7. Email SIF file to admin as attachment.
8. Populate `OliveEntry` tab.

## WF-C: Distribution & Reports

1. Manual trigger — acts as human approval gate after payroll review.
2. Read `Payroll` for the month.
3. Per employee: render payslip → PDF inside n8n → email via SMTP with PDF attached → mock-WhatsApp HTTP call.
4. Summary report: totals per client account, headcount, exceptions count — emailed to admin and written to sheet.

## Error handling

- Webhook secret mismatch → HTTP 401 (WF-A).
- Groq failure or unparseable payload → row to `Exceptions`, never silently dropped.
- WF-B exception guard blocks runs with unresolved anomalies.
- `onError: continueRegularOutput` permitted on Sheets reads only — never on payroll writes.

## Testing

Seed data: ~8 fake employees across 2 client accounts, one month of attendance with planted
anomalies (unknown employee ID, 16-hour shift, missing week). Test script per workflow,
following Workflow 4's 11-scenario suite pattern. All employee data fictional — no PII.

## Out of scope

- Real WhatsApp Business API (mocked; swap path documented)
- Olive Payroll direct integration (workaround via `OliveEntry` tab)
- VPS deployment (local Docker only)
- Multi-currency (AED only)

## Docker environment additions

```bash
-e N8N_BLOCK_ENV_ACCESS_IN_NODE=false   # already required by Workflow 4
-e WEBHOOK_SECRET=your-secret-here       # already required by Workflow 4
# plus, if Code-node PDF route chosen:
-e NODE_FUNCTION_ALLOW_EXTERNAL=pdfkit
```
