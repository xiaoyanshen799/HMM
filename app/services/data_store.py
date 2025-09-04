from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

_DATA: List[Dict[str, Any]] = []
_CANDIDATES: Dict[str, Dict[str, Any]] = {}


def _default_data_path() -> Path:
	root = Path(__file__).resolve().parents[2]
	return root / "data" / "offers.json"


def load_offers(path: Optional[str] = None) -> None:
	global _DATA
	data_path = Path(path) if path else Path(os.getenv("BROKER_DATA_PATH", _default_data_path()))
	if data_path.exists():
		with data_path.open("r", encoding="utf-8") as f:
			_DATA = json.load(f)
	else:
		_DATA = []


def get_offers() -> List[Dict[str, Any]]:
	return list(_DATA)


def store_candidate(bundle_id: str, bundle: Dict[str, Any]) -> None:
	_CANDIDATES[bundle_id] = bundle


def get_candidate(bundle_id: str) -> Optional[Dict[str, Any]]:
	return _CANDIDATES.get(bundle_id)
