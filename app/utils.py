from __future__ import annotations

from typing import Any, Iterable, List, Optional, Tuple


def parse_bool(text: str) -> Optional[bool]:
	lower = text.lower()
	if lower in {"true", "1", "yes", "y"}:
		return True
	if lower in {"false", "0", "no", "n"}:
		return False
	return None


def coerce_value(text: str) -> Any:
	b = parse_bool(text)
	if b is not None:
		return b
	try:
		if "." in text:
			return float(text)
		return int(text)
	except Exception:
		return text


def _apply_selector(seq: Iterable[Any], selector: str) -> Optional[Any]:
	# selector pattern: name=VALUE or key=VALUE
	if not isinstance(seq, Iterable):
		return None
	if not selector or "=" not in selector:
		return None
	key, value = selector.split("=", 1)
	value_cmp: Any = coerce_value(value)
	for item in seq:
		if isinstance(item, dict) and key in item and item[key] == value_cmp:
			return item
	return None


def get_by_dot_path(data: Any, path: str) -> Any:
	"""Resolve nested values using a dot path with optional single selector: a.b[listKey=foo].c"""
	current: Any = data
	for segment in path.split("."):
		if current is None:
			return None
		# handle selector in segment
		if "[" in segment and segment.endswith("]"):
			prefix, bracket = segment.split("[", 1)
			selector = bracket[:-1]
			if prefix:
				current = current.get(prefix) if isinstance(current, dict) else None
			# apply selector to list
			if isinstance(current, list):
				current = _apply_selector(current, selector)
			else:
				return None
		else:
			current = current.get(segment) if isinstance(current, dict) else None
	return current


# Filter evaluation

def op_eq(a: Any, b: Any) -> bool:
	return a == b


def op_in(a: Any, bs: Iterable[Any]) -> bool:
	return a in bs


def op_gte(a: Any, b: Any) -> bool:
	try:
		return float(a) >= float(b)
	except Exception:
		return False


def op_lte(a: Any, b: Any) -> bool:
	try:
		return float(a) <= float(b)
	except Exception:
		return False


def apply_predicate(item: dict, predicate: dict) -> bool:
	# predicate like {"eq":["market","mp_clients"]}
	if not predicate or not isinstance(predicate, dict):
		return True
	op, args = next(iter(predicate.items()))
	if op == "and":
		return all(apply_predicate(item, p) for p in args)
	if op == "or":
		return any(apply_predicate(item, p) for p in args)
	if not isinstance(args, list) or not args:
		return True
	field = args[0]
	value = args[1] if len(args) > 1 else None
	resolved = get_by_dot_path(item, field)
	if op == "eq":
		return op_eq(resolved, value)
	if op == "in":
		values = args[1] if isinstance(args[1], list) else []
		return op_in(resolved, values)
	if op == "gte":
		return op_gte(resolved, value)
	if op == "lte":
		return op_lte(resolved, value)
	return True


def filter_items(items: List[dict], predicate: dict) -> List[dict]:
	if not predicate:
		return items
	if "and" in predicate or "or" in predicate:
		return [it for it in items if apply_predicate(it, predicate)]
	# default: treat flat key->values as eq or in semantics
	result: List[dict] = []
	for it in items:
		ok = True
		for key, val in predicate.items():
			resolved = get_by_dot_path(it, key)
			if isinstance(val, list):
				if resolved not in val:
					ok = False
					break
			else:
				if resolved != val:
					ok = False
					break
		if ok:
			result.append(it)
	return result


def _normalize_sort_value(value: Any) -> Any:
	if value is None:
		return None
	# number-like
	try:
		return float(value)
	except Exception:
		pass
	# fallback to string for consistent ordering
	try:
		return str(value)
	except Exception:
		return ""


def sort_items(items: List[dict], sort_keys: List[Tuple[str, str]]) -> List[dict]:
	# Stable multi-pass: apply last key first; place missing values last
	result = list(items)
	for field, order in reversed(sort_keys):
		rev = (order == "desc")
		def key_fn(it: dict):
			v = get_by_dot_path(it, field)
			nv = _normalize_sort_value(v)
			missing = nv is None
			return (missing, nv)
		result = sorted(result, key=key_fn, reverse=rev)
	return result


def paginate(items: List[dict], limit: int, cursor: Optional[str]) -> Tuple[List[dict], Optional[str], bool]:
	start = 0
	if cursor:
		try:
			start = int(cursor)
		except Exception:
			start = 0
	end = start + max(0, limit)
	slice_ = items[start:end]
	has_more = end < len(items)
	next_cursor = str(end) if has_more else None
	return slice_, next_cursor, has_more
