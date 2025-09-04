from __future__ import annotations

import math
import random
from typing import Any, Dict, List

from fastapi import APIRouter

from app.services.data_store import get_offers, store_candidate
from app.utils import filter_items, get_by_dot_path

router = APIRouter(prefix="/match", tags=["match"])


def estimate_round_time_s(client_offer: Dict[str, Any], agg_offer: Dict[str, Any], typical_model_mb: float = 50.0) -> float:
	# Very rough rule: comm time (bottleneck of client/aggregator) + client compute factor
	client_bw = (client_offer.get("capabilities", {}).get("network", {}).get("max_bandwidth_gbps") or 0.1)
	agg_bw = (agg_offer.get("capabilities", {}).get("network", {}).get("max_bandwidth_gbps") or 0.1)
	link_bw = min(client_bw, agg_bw)
	comm_s = (typical_model_mb * 8.0) / (max(link_bw, 0.01) * 1000.0)
	clock = client_offer.get("capabilities", {}).get("compute", {}).get("clock_rate") or 1.0
	vcpus = client_offer.get("capabilities", {}).get("compute", {}).get("vcpus") or 1
	k = 3.0
	compute_s = k * (1.0 / max(vcpus * float(clock), 1.0))
	return max(0.05, comm_s + compute_s)


def estimate_p95_ms(round_time_s: float) -> float:
	# Simplified p95 model
	jitter = 0.2 * round_time_s
	return (round_time_s + jitter) * 1000.0


@router.post("")
async def match_post(body: Dict[str, Any]) -> Dict[str, Any]:
	req = body.get("requirements") or {}
	clients_needed = int(req.get("clients_needed") or 1)
	region_allow = req.get("region_allow") or []
	slo_req = req.get("slo") or {}
	data_req = req.get("data") or {}
	bundled_required = bool(data_req.get("bundled_required"))
	modalities = data_req.get("modality") or []

	# Select clients
	clients = get_offers()
	pred: Dict[str, Any] = {"market": "mp_clients"}
	if bundled_required:
		pred["data.bundled"] = True
	if region_allow:
		pred["region"] = region_allow
	filtered_clients = filter_items(clients, pred)
	# modality filter if required
	if modalities:
		def has_modality(offer: Dict[str, Any]) -> bool:
			assets = (offer.get("data") or {}).get("assets") or []
			mods = {a.get("modality") for a in assets if isinstance(a, dict)}
			return any(m in mods for m in modalities)
		filtered_clients = [c for c in filtered_clients if has_modality(c)]

	# Allocate instances from cheapest offers first. Prefer single-offer fulfillment.
	if not filtered_clients:
		return {"candidates": [], "fbc": 0, "explanations": []}

	def unit_price(offer: Dict[str, Any]) -> float:
		price = get_by_dot_path(offer, "pricing.dimensions[name=compute.on_demand].price")
		try:
			return float(price)
		except Exception:
			return 1e9

	# Sort by price ascending
	filtered_clients.sort(key=unit_price)

	# Determine per-offer capacity if provided; else assume large
	def offer_capacity(offer: Dict[str, Any]) -> int:
		cap = ((offer.get("capabilities") or {}).get("limits") or {}).get("max_instances")
		try:
			return int(cap) if cap is not None else 10**9
		except Exception:
			return 10**6

	remaining = clients_needed
	allocation: Dict[str, Dict[str, Any]] = {}
	for offer in filtered_clients:
		if remaining <= 0:
			break
		cap = offer_capacity(offer)
		if cap <= 0:
			continue
		use = min(cap, remaining)
		oid = offer.get("offer_id")
		allocation[oid] = {"offer": offer, "count": use}
		remaining -= use

	if remaining > 0:
		# Not enough capacity across offers
		return {"candidates": [], "fbc": 0, "explanations": []}

	selected_offers: List[Dict[str, Any]] = [info["offer"] for info in allocation.values()]

	# Pick an aggregator: cheapest that can host total clients
	needed_total = clients_needed
	aggs = filter_items(get_offers(), {"market": "mp_agg"})
	def agg_price(a: Dict[str, Any]) -> float:
		price = get_by_dot_path(a, "pricing.dimensions[name=compute.on_demand].price")
		try:
			return float(price)
		except Exception:
			return 1e9
	aggs = [a for a in aggs if ((a.get("capabilities") or {}).get("limits") or {}).get("max_clients", 0) >= needed_total]
	aggs.sort(key=agg_price)
	agg = aggs[0] if aggs else None

	if not selected_offers or not agg:
		return {"candidates": [], "fbc": 0, "explanations": []}

	# Aggregate estimates
	round_time_s_vals = [estimate_round_time_s(c, agg) for c in selected_offers]
	round_time_s = float(max(round_time_s_vals))
	p95_ms = float(estimate_p95_ms(round_time_s))
	success_prob = float(max(0.5, 1.0 - (round_time_s - 0.5) * 0.1))

	# SLO check: try faster aggregator if current violates p95 target
	slo_p95 = slo_req.get("p95_ms")
	if slo_p95 is not None:
		try:
			slo_p95 = float(slo_p95)
		except Exception:
			slo_p95 = None
	if slo_p95 is not None and p95_ms > slo_p95 and aggs:
		def agg_bw(a: Dict[str, Any]) -> float:
			bw = get_by_dot_path(a, "capabilities.network.max_bandwidth_gbps")
			try:
				return float(bw)
			except Exception:
				return 0.0
		for a in sorted(aggs, key=agg_bw, reverse=True):
			rt_vals = [estimate_round_time_s(c, a) for c in selected_offers]
			rt = float(max(rt_vals))
			p95_try = float(estimate_p95_ms(rt))
			if p95_try <= slo_p95:
				agg = a
				round_time_s = rt
				p95_ms = p95_try
				break
		else:
			return {"candidates": [], "fbc": 0, "explanations": [{"why": ["violates SLO p95", f"est={p95_ms}", f"target={slo_p95}"]}]}

	bundle_id = f"B{random.randint(1000,9999)}"
	bundle = {
		"bundle_id": bundle_id,
		"clients": [{"offer_id": oid, "count": info["count"]} for oid, info in allocation.items()],
		"aggregator": {"offer_id": agg.get("offer_id")},
		"data_summary": {
			"bundled": bundled_required,
			"modalities": modalities or [],
			"total_size_gb_est": sum(
				(
					sum(((a.get("stats") or {}).get("size_gb") or 0) for a in ((info["offer"].get("data") or {}).get("assets") or []))
				) * info["count"]
				for info in allocation.values()
			),
			"included_transfer_gb_total": 0,
		},
		"est": {"round_time_s": round(round_time_s, 3), "p95_ms": round(p95_ms, 1), "success_prob": round(success_prob, 2)},
		"notes": ["auto-selected", "simplified estimates"] + (["meets SLO"] if (slo_p95 is not None and p95_ms <= slo_p95) else []),
	}
	store_candidate(bundle_id, bundle)
	return {"candidates": [bundle], "fbc": 1, "explanations": [{"bundle_id": bundle_id, "why": ["bundled data" if bundled_required else "no data req", "region fit" if region_allow else "region any"]}]}
