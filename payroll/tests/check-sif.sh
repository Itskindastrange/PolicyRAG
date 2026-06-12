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
