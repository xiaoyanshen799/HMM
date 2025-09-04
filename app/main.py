from fastapi import FastAPI

from app.routers import contract, discover, evaluate, match
from app.startup import register_startup

app = FastAPI(title="Broker2 API", version="0.1.0")

register_startup(app)

app.include_router(discover.router)
app.include_router(evaluate.router)
app.include_router(match.router)
app.include_router(contract.router)


@app.get("/")
async def root():
	return {"service": "broker2", "status": "ok"}
