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
