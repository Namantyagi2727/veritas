"""Live agent events: one in-memory log per deal's latest investigation, streamed over SSE."""
from __future__ import annotations

import asyncio
import json
import threading

EVENT_DELAY_S = 0.4  # pause between events on the stream, so the lanes fill in visibly
POLL_S = 0.1


class Run:
    """The events of one investigation. The worker thread appends; streams read."""

    def __init__(self):
        self.events: list[dict] = []
        self.finished = threading.Event()

    @property
    def done(self) -> bool:
        return self.finished.is_set()

    def publish(self, event: dict) -> None:
        self.events.append(event)


_runs: dict[str, Run] = {}


def start(deal_id: str) -> Run:
    _runs[deal_id] = Run()
    return _runs[deal_id]


def current(deal_id: str) -> Run | None:
    return _runs.get(deal_id)


def running(deal_id: str) -> bool:
    run = _runs.get(deal_id)
    return run is not None and not run.done


async def sse(deal_id: str):
    """The deal's latest investigation as SSE text: every event from the start, then `done`."""
    run = _runs.get(deal_id)
    sent = 0
    while run is not None:
        while sent < len(run.events):
            yield f"data: {json.dumps(run.events[sent])}\n\n"
            sent += 1
            await asyncio.sleep(EVENT_DELAY_S)
        if run.done and sent == len(run.events):
            break
        await asyncio.sleep(POLL_S)
    yield f"event: done\ndata: {json.dumps({'deal_id': deal_id})}\n\n"
