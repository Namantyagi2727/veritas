"""Veritas API: one FastAPI app on http://localhost:8000. Endpoints are in docs/CONTRACT.md.

Run from the repo root: uvicorn backend.app:app --reload --port 8000
"""
from __future__ import annotations

import importlib.util
import logging
import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from starlette.exceptions import HTTPException

from backend import audit, db, events, investigations
from backend.agents.clients import GEMINI_MODEL, live_mode, now_iso
from backend.errors import ApiError
from backend.firewall import api as firewall_api
from backend.payout import api as payout_api
from backend.payout import ledger
from backend import replay as replay_api

load_dotenv()  # values from .env; variables that are already set win

log = logging.getLogger("veritas.app")

HTTP_ERROR_CODES = {404: "not_found", 405: "method_not_allowed"}


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.get_store()  # connect at startup, so a fallback to memory is logged before any request
    yield


app = FastAPI(title="Veritas", lifespan=lifespan)
app.state.kill_switch = False


@app.middleware("http")  # registered before CORS, so it runs inside it
async def answer_unexpected_errors(request: Request, call_next):
    try:
        return await call_next(request)
    except Exception:
        log.exception("Unhandled error on %s %s", request.method, request.url.path)
        return error_response(500, "internal", "Something went wrong on the server.")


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


def deal_view(deal: dict) -> dict:
    status = "investigating" if events.running(deal["id"]) else deal["status"]
    return {**deal, "status": status,
            "verdicts": payout_api.verdicts_for(deal["id"], wait=False)}


def services() -> list[dict]:
    """What each outside service is doing right now, for the status row on the screen.
    Status only: never a key, a connection string or a full id."""
    on_mongo = db.get_store().kind == "mongo"
    disk = os.getenv("ARCHIL_DISK_ID", "")
    on_archil = bool(os.getenv("ARCHIL_API_KEY") and disk) and importlib.util.find_spec("archil") is not None
    search_live = live_mode() and bool(os.getenv("YOU_API_KEY"))
    model_live = live_mode() and bool(os.getenv("GEMINI_API_KEY"))
    return [
        {"id": "mongodb", "label": "MongoDB Atlas", "live": on_mongo,
         "detail": "connected" if on_mongo else "fallback: memory"},
        {"id": "archil", "label": "Archil", "live": on_archil,
         "detail": f"disk …{disk[-6:]}" if on_archil else "fallback: local folder"},
        {"id": "youcom", "label": "You.com", "live": search_live,
         "detail": "official domains only · " + ("live" if search_live else "saved copy")},
        {"id": "gemini", "label": "Gemini", "live": model_live,
         "detail": GEMINI_MODEL + (" · live" if model_live else " · saved copy")},
    ]


@app.get("/health")
def health(request: Request):
    return {"ok": True, "live_mode": live_mode(), "kill_switch": request.app.state.kill_switch,
            "store": db.get_store().kind, "services": services()}


@app.get("/deals")
def list_deals():
    return [deal_view(deal) for deal in investigations.list_deals()]


@app.get("/deals/{deal_id}")
def get_deal(deal_id: str):
    return deal_view(investigations.find_deal(deal_id))


@app.post("/deals/{deal_id}/investigate")
def investigate(deal_id: str):
    investigations.start(investigations.find_deal(deal_id))
    return {"started": True}


@app.get("/deals/{deal_id}/events")
async def deal_events(deal_id: str):
    investigations.find_deal(deal_id)
    return StreamingResponse(events.sse(deal_id), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache"})


@app.get("/audit")
def audit_log(deal_id: str | None = None):
    return audit.events_for(deal_id)


PACKET_SOURCE_FIELDS = ("id", "url", "kind", "fetched_at", "sha256")


@app.get("/deals/{deal_id}/audit-packet")
def audit_packet(deal_id: str):
    """Everything behind a deal's payouts in one downloadable file: the deal, the verdicts,
    the quoted facts, which sources were read (hash only, not the content), the sandbox ledger
    rows and the audit log. Read-only: it writes no audit event."""
    deal = investigations.find_deal(deal_id)
    run = investigations.latest(deal_id) or {}
    packet = {
        "deal": deal,
        "verdicts": payout_api.verdicts_for(deal_id, wait=False),
        "facts": run.get("facts", []),
        "sources": [{field: source.get(field) for field in PACKET_SOURCE_FIELDS}
                    for source in run.get("sources", [])],
        "ledger": [ledger.as_payout(row) for row in ledger.sent(deal_id)],
        "audit": audit.events_for(deal_id),
        "generated_at": now_iso(),
    }
    return JSONResponse(packet, headers={
        "Content-Disposition": f'attachment; filename="veritas-audit-{deal["id"]}.json"'})


app.include_router(payout_api.router)    # verdicts, proposals, approval
app.include_router(firewall_api.router)  # kill switch, attacks, scoreboard
app.include_router(replay_api.router)    # replay on the stored evidence snapshot (stretch)
