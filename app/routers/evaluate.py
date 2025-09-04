from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter

from app.services.data_store import get_offers
from app.utils import filter_items, get_by_dot_path, paginate, sort_items

router = APIRouter(prefix="/evaluate", tags=["evaluate"])


@router.post("")
async def evaluate_post(body: Dict[str, Any]) -> Dict[str, Any]:
	incoming = body.get("offers")
	filters: Dict[str, Any] = body.get("filters") or {}
	sort_spec: List[Dict[str, str]] = body.get("sort") or []
	topk: Optional[int] = body.get("topk")

	base: List[Dict[str, Any]] = incoming if isinstance(incoming, list) and incoming else get_offers()
	filtered = filter_items(base, filters)
	# Build sort keys list
	sort_keys: List[Tuple[str, str]] = []
	for s in sort_spec:
		by = s.get("by")
		order = (s.get("order") or "asc").lower()
		if by:
			sort_keys.append((by, order))
	if sort_keys:
		filtered = sort_items(filtered, sort_keys)
	if topk is not None:
		filtered = filtered[: max(0, int(topk))]
	return {"candidates": filtered, "count": len(filtered)}
