#!/usr/bin/env bash
set -euo pipefail
BASE_URL=${BASE_URL:-http://localhost:8000}

say() { echo -e "\n=== $* ==="; }

say "Root"
curl -s "$BASE_URL/" | jq . || curl -s "$BASE_URL/" | cat

say "/discover GET clients bundled mqtt in us-east-1"
curl -s "$BASE_URL/discover?market=mp_clients&region=us-east-1&data.bundled=true&capabilities.apis.control=mqtt&limit=5" | jq . || true

say "/discover POST clients vcpu>=4 in us-east-1 or us-west-2"
curl -s -X POST "$BASE_URL/discover" -H 'Content-Type: application/json' -d '{
  "filter": {"and": [
    {"eq":["market","mp_clients"]},
    {"in":["region", ["us-east-1","us-west-2"]]},
    {"gte":["capabilities.compute.vcpus", 4]}
  ]},
  "limit": 10
}' | jq . || true

say "/evaluate clients by on_demand asc then vcpus desc"
curl -s -X POST "$BASE_URL/evaluate" -H 'Content-Type: application/json' -d '{
  "filters": {"market":"mp_clients"},
  "sort": [
    {"by":"pricing.dimensions[name=compute.on_demand].price","order":"asc"},
    {"by":"capabilities.compute.vcpus","order":"desc"}
  ],
  "topk": 5
}' | jq . || true

say "/match need 12 clients, bundled image/video, p95<=1500 in us-east-1"
curl -s -X POST "$BASE_URL/match" -H 'Content-Type: application/json' -d '{
  "task":"fl",
  "requirements":{
    "clients_needed":12,
    "region_allow":["us-east-1"],
    "slo":{"p95_ms":1500},
    "data":{"bundled_required":true, "modality":["image","video"]}
  }
}' | jq . || true

# Feasible large allocation (us-east-1 bundled capacity = 500 + 400 = 900)
say "/match need 800 clients -> allocate within us-east-1 capacity"
LARGE=$(curl -s -X POST "$BASE_URL/match" -H 'Content-Type: application/json' -d '{
  "task":"fl",
  "requirements":{
    "clients_needed":800,
    "region_allow":["us-east-1"],
    "data":{"bundled_required":true}
  }
}')
echo "$LARGE" | jq '.candidates[0]' || echo "$LARGE"

say "/contract using a fresh bundle id"
MATCH_JSON=$(curl -s -X POST "$BASE_URL/match" -H 'Content-Type: application/json' -d '{
  "task":"fl",
  "requirements":{
    "clients_needed":3,
    "data":{"bundled_required":true}
  }
}')
echo "$MATCH_JSON" | jq . >/dev/null 2>&1 || { echo "$MATCH_JSON"; exit 0; }
BID=$(echo "$MATCH_JSON" | jq -r '.candidates[0].bundle_id // ""')
if [ -n "$BID" ]; then
  curl -s -X POST "$BASE_URL/contract" -H 'Content-Type: application/json' -d '{"bundle_id":"'"$BID"'"}' | jq . || true
else
  echo "No bundle_id produced by /match"
fi

say "Done."
