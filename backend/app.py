"""Veritas API: one FastAPI app on http://localhost:8000. Endpoints are in docs/CONTRACT.md.

Run from the repo root: uvicorn backend.app:app --reload --port 8000
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
from contextlib import asynccontextmanager
from importlib import import_module

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from starlette.exceptions import HTTPException

from backend import db, stubs
from backend.errors import ApiError

load_dotenv()  # values from .env; variables that are already set win

log = logging.getLogger("veritas.app")

# Routers that replace stubs. Each module exports `router`; until it exists, the stub answers.
OWNER_ROUTERS = ("backend.payout.api", "backend.firewall.api")

HTTP_ERROR_CODES = {404: "not_found", 405: "method_not_allowed"}


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.get_store()  # connect at startup, so a fallback to memory is logged before any request
    yield


app = FastAPI(title="Veritas", lifespan=lifespan)
app.state.kill_switch = False
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def error_response(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": {"code": code, "message": message}})


@app.exception_handler(ApiError)
async def on_api_error(request: Request, exc: ApiError):
    return error_response(exc.status, exc.code, exc.message)


@app.exception_handler(HTTPException)
async def on_http_error(request: Request, exc: HTTPException):
    return error_response(exc.status_code, HTTP_ERROR_CODES.get(exc.status_code, "http_error"),
                          str(exc.detail))


@app.exception_handler(RequestValidationError)
async def on_invalid_request(request: Request, exc: RequestValidationError):
    problems = "; ".join(f"{'.'.join(str(part) for part in err['loc'])}: {err['msg']}"
                         for err in exc.errors())
    return error_response(422, "invalid_request", problems or "The request is not valid.")


@app.exception_handler(Exception)
async def on_unexpected_error(request: Request, exc: Exception):
    log.exception("Unhandled error on %s %s", request.method, request.url.path)
    return error_response(500, "internal", "Something went wrong on the server.")


def live_mode() -> bool:
    return os.getenv("LIVE_MODE", "0") == "1"


@app.get("/health")
def health(request: Request):
    return {"ok": True, "live_mode": live_mode(), "kill_switch": request.app.state.kill_switch,
            "store": db.get_store().kind}


@app.get("/deals")
def list_deals():
    return stubs.fixture("deals")


@app.get("/deals/{deal_id}")
def get_deal(deal_id: str):
    return stubs.find_deal(deal_id)


@app.post("/deals/{deal_id}/investigate")
def investigate(deal_id: str):
    stubs.find_deal(deal_id)
    return {"started": True}


@app.get("/deals/{deal_id}/events")
async def deal_events(deal_id: str):
    stubs.find_deal(deal_id)
    events = stubs.fixture("events")

    async def stream():
        for event in events:
            yield f"data: {json.dumps({**event, 'deal_id': deal_id})}\n\n"
            await asyncio.sleep(stubs.EVENT_DELAY_S)
        yield f"event: done\ndata: {json.dumps({'deal_id': deal_id})}\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache"})


def include_owner_router(module_name: str) -> None:
    try:
        module = import_module(module_name)
    except ModuleNotFoundError as exc:
        # Skip only when the module itself is not written yet; a missing import inside it is a bug.
        if exc.name and (module_name == exc.name or module_name.startswith(exc.name + ".")):
            return
        raise
    app.include_router(module.router)


for _name in OWNER_ROUTERS:
    include_owner_router(_name)
app.include_router(stubs.router)  # last, so a real route with the same path wins
