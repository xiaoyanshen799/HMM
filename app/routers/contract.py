from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, HTTPException

from app.services.data_store import get_candidate

router = APIRouter(prefix="/contract", tags=["contract"])


@router.post("")
async def contract_post(body: Dict[str, Any]) -> Dict[str, Any]:
	bundle_id = body.get("bundle_id")
	if not bundle_id:
		raise HTTPException(status_code=400, detail="bundle_id required")
	bundle = get_candidate(str(bundle_id))
	if not bundle:
		raise HTTPException(status_code=404, detail="bundle not found")
	# Create a simple ContractPack
	return {
		"bundle_id": bundle_id,
		"contracts": [
			{
				"market": "mp_clients",
				"contract_url": "https://marketplace.example/contract/clients",
				"api_endpoints": {"provision": "https://api.example/clients/provision"},
				"params_template": {"offer_ids": [c["offer_id"] for c in bundle.get("clients", [])]},
				"steps": ["login", "review", "accept"],
			},
			{
				"market": "mp_agg",
				"contract_url": "https://marketplace.example/contract/aggregator",
				"api_endpoints": {"provision": "https://api.example/aggregator/provision"},
				"params_template": {"offer_id": (bundle.get("aggregator") or {}).get("offer_id")},
				"steps": ["login", "review", "accept"],
			},
		],
	}
