from __future__ import annotations

from fastapi import FastAPI

from app.services.data_store import load_offers


def register_startup(app: FastAPI) -> None:
	@app.on_event("startup")
	async def _load_data() -> None:
		load_offers()
