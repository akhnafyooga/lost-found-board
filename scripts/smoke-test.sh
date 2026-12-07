#!/usr/bin/env bash
# Exercises every endpoint in the API contract and prints status codes + bodies.
# Usage:  ./scripts/smoke-test.sh http://<EC2-PUBLIC-IP>
# Save the output as testing evidence:  ./scripts/smoke-test.sh http://1.2.3.4 | tee evidence/api-smoke-test.txt
set -u
BASE="${1:-http://localhost}"
J='Content-Type: application/json'

step() { printf '\n=== %s\n' "$1"; }
call() { curl -s -w '\nHTTP %{http_code}\n' "$@"; }

step "1. GET /api/listings (list)"
call "$BASE/api/listings"

step "2. POST valid found report -> expect 201"
RESP=$(curl -s -H "$J" -d '{"kind":"found","title":"blue umbrella","location":"Library desk","observed_date":"2026-12-01"}' "$BASE/api/listings")
echo "$RESP"
ID=$(echo "$RESP" | sed -n 's/.*"id": *"\([^"]*\)".*/\1/p')
echo "new id: $ID"

step "3. POST blank title -> expect 400"
call -H "$J" -d '{"kind":"found","title":"  ","location":"Library desk","observed_date":"2026-12-01"}' "$BASE/api/listings"

step "4. POST invalid kind -> expect 400"
call -H "$J" -d '{"kind":"stolen","title":"wallet","location":"Canteen","observed_date":"2026-12-01"}' "$BASE/api/listings"

step "5. PATCH location -> expect 200"
call -X PATCH -H "$J" -d '{"location":"Main gate security post"}' "$BASE/api/listings/$ID"

step "6. PATCH status resolved -> expect 200"
call -X PATCH -H "$J" -d '{"status":"resolved"}' "$BASE/api/listings/$ID"

step "7. PATCH invalid status -> expect 400"
call -X PATCH -H "$J" -d '{"status":"lost"}' "$BASE/api/listings/$ID"

step "8. DELETE -> expect 204"
call -X DELETE "$BASE/api/listings/$ID"

step "9. PATCH deleted id -> expect 404"
call -X PATCH -H "$J" -d '{"status":"resolved"}' "$BASE/api/listings/$ID"

step "10. DELETE unknown id -> expect 404"
call -X DELETE "$BASE/api/listings/00000000-0000-0000-0000-000000000000"
