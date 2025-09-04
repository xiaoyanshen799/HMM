from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Query, Request

from app.services.data_store import get_offers
from app.utils import coerce_value, filter_items, paginate

router = APIRouter(prefix="/discover", tags=["discover"])


@router.get("")
async def discover_get(request: Request,
	limit: int = Query(100, ge=1, le=1000),
	cursor: Optional[str] = Query(None)) -> Dict[str, Any]:
	# Parse query params into flat predicate; multi-values separated by comma
	flat: Dict[str, Any] = {}
	for key, value in request.query_params.multi_items():
		if key in {"limit", "cursor"}:
			continue
		values = [v for v in value.split(",") if v != ""]
		if len(values) > 1:
			flat[key] = [coerce_value(v) for v in values]
		else:
			flat[key] = coerce_value(values[0])

	all_offers = get_offers()
	filtered = filter_items(all_offers, flat)
	slice_, next_cursor, has_more = paginate(filtered, limit, cursor)
	# Build source counts by market
	source: Dict[str, int] = {}
	for it in slice_:
		market = it.get("market")
		if market:
			source[market] = source.get(market, 0) + 1

	return {
		"offers": slice_,
		"paging": {"cursor": next_cursor, "has_more": has_more},
		"source": source,
	}


@router.post("")
async def discover_post(body: Dict[str, Any]) -> Dict[str, Any]:
	filter_obj = body.get("filter") or {}
	limit = int(body.get("limit") or 100)
	cursor = body.get("cursor")
	all_offers = get_offers()
	filtered = filter_items(all_offers, filter_obj)
	slice_, next_cursor, has_more = paginate(filtered, limit, cursor)
	return {
		"offers": slice_,
		"paging": {"cursor": next_cursor, "has_more": has_more},
		"source": {},
	}
