"""The outside world for the agents: You.com search, page fetch, Gemini.

LIVE_MODE=0 (default): every call is answered from the deal's saved files in
fixtures/sources/<deal_id>/. LIVE_MODE=1: calls go out, each good answer is saved to those
files, and a failed call (no credits, rate limit, timeout, missing key) falls back to the saved
answer. Agents call search/fetch/generate and never know which mode they are in.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from datetime import datetime, timezone
from html import unescape
from pathlib import Path
from urllib.parse import urlparse

import httpx

from backend.agents import registry

SOURCES_DIR = Path(__file__).resolve().parents[2] / "fixtures" / "sources"
YOU_SEARCH_URL = "https://ydc-index.io/v1/search"
GEMINI_MODEL = "gemini-3.5-flash-lite"
GEMINI_URL = ("https://generativelanguage.googleapis.com/v1beta/models/"
              f"{GEMINI_MODEL}:generateContent")
TIMEOUT_S = 20
SEARCH_COUNT = 5
MAX_PAGE_CHARS = 20000


class NotSaved(Exception):
    """There is no saved answer for this call."""


class MissingKey(Exception):
    pass


class RedirectedOffSite(Exception):
    pass


def same_site(url_a: str, url_b: str) -> bool:
    a, b = (urlparse(url_a).hostname or ""), (urlparse(url_b).hostname or "")
    return bool(a) and (a == b or a.endswith("." + b) or b.endswith("." + a))


def live_mode() -> bool:
    return os.getenv("LIVE_MODE", "0") == "1"


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def require_key(name: str) -> str:
    key = os.getenv(name, "")
    if not key:
        raise MissingKey(name)
    return key


def reason_for(exc: Exception) -> str:
    """A short reason that is safe to show: never the message, which can hold a URL or key."""
    if isinstance(exc, MissingKey):
        return f"{exc.args[0]} is not set"
    if isinstance(exc, httpx.HTTPStatusError):
        status = exc.response.status_code
        return {402: "no credits left", 429: "rate limit"}.get(status, f"HTTP {status}")
    if isinstance(exc, httpx.TimeoutException):
        return "timeout"
    if isinstance(exc, RedirectedOffSite):
        return "redirected to another site"
    return type(exc).__name__


def html_to_text(html: str) -> str:
    html = re.sub(r"(?is)<(script|style|noscript)\b.*?</\1>", " ", html)
    return re.sub(r"\s+", " ", unescape(re.sub(r"(?s)<[^>]+>", " ", html))).strip()


class CaseFiles:
    """The saved answers for one deal: search.json, sources.json and llm.json."""

    def __init__(self, deal_id: str, root: Path):
        if not re.fullmatch(r"[A-Za-z0-9_\-]+", deal_id):
            raise ValueError("deal id is not a safe folder name")
        self.dir = Path(root) / deal_id

    def _load(self, kind: str) -> dict:
        path = self.dir / f"{kind}.json"
        return json.loads(path.read_text()) if path.exists() else {}

    def get(self, kind: str, key: str):
        saved = self._load(kind)
        if key not in saved:
            raise NotSaved(f"{kind}: {key}")
        return saved[key]

    def put(self, kind: str, key: str, value) -> None:
        saved = self._load(kind)
        saved[key] = value
        self.dir.mkdir(parents=True, exist_ok=True)
        (self.dir / f"{kind}.json").write_text(
            json.dumps(saved, indent=2, ensure_ascii=False) + "\n")


class Clients:
    def __init__(self, deal_id: str, live: bool | None = None, root: Path = SOURCES_DIR,
                 http: httpx.Client | None = None, on_fallback=None):
        self.files = CaseFiles(deal_id, root)
        self.live = live_mode() if live is None else live
        self._http = http
        self.on_fallback = on_fallback or (lambda kind, key, reason: None)

    @property
    def http(self) -> httpx.Client:
        if self._http is None:
            self._http = httpx.Client(timeout=TIMEOUT_S, follow_redirects=True)
        return self._http

    def _answer(self, kind: str, key: str, call_live):
        if not self.live:
            return self.files.get(kind, key)
        try:
            value = call_live()
        except Exception as exc:  # any live failure must end in the saved answer, not an error
            self.on_fallback(kind, key, reason_for(exc))
            return self.files.get(kind, key)
        self.files.put(kind, key, value)
        return value

    def search(self, key: str, query: str, domains: list[str] | None = None) -> list[dict]:
        """Search hits as [{url, title, snippet}]. `key` names the saved answer."""
        return self._answer("search", key, lambda: self._you_search(query, domains))

    def fetch(self, url: str) -> dict:
        """A page as {id, title, text, fetched_at, sha256}, plus `record` for a registry record."""
        return self._answer("sources", url, lambda: self._fetch_page(url))

    def generate(self, key: str, prompt: str, schema: dict | None = None) -> dict:
        """The model's JSON answer to a prompt. `key` names the saved answer. `schema` is sent
        with a live call as Gemini's response schema, so the answer has that shape."""
        return self._answer("llm", key, lambda: self._gemini(prompt, schema))

    def _you_search(self, query: str, domains: list[str] | None) -> list[dict]:
        body = {"query": query, "count": SEARCH_COUNT}
        if domains:
            body["include_domains"] = domains
        response = self.http.post(YOU_SEARCH_URL, json=body,
                                  headers={"X-API-Key": require_key("YOU_API_KEY")})
        response.raise_for_status()
        hits = []
        for hit in (response.json().get("results") or {}).get("web") or []:
            passages = ((hit.get("contents") or {}).get("highlights") or hit.get("snippets")
                        or [hit.get("description", "")])
            if str(hit.get("url", "")).startswith(("http://", "https://")):
                hits.append({"url": hit["url"], "title": hit.get("title", ""),
                             "snippet": passages[0]})
        return hits

    def _fetch_page(self, url: str) -> dict:
        registry_api = registry.api_url_for(url)
        response = self.http.get(registry_api or url)
        response.raise_for_status()
        if not same_site(str(response.url), registry_api or url):
            raise RedirectedOffSite(url)  # the source kind was judged from the address we asked
        try:  # keep the id of a page we already know, so saved model answers still match it
            page_id = self.files.get("sources", url)["id"]
        except NotSaved:
            page_id = "src_" + hashlib.sha1(url.encode()).hexdigest()[:8]
        page = {"id": page_id, "fetched_at": now_iso(),
                "sha256": hashlib.sha256(response.content).hexdigest()}
        if registry_api:
            study = response.json()
            return {**page, "title": registry.title_of(study),
                    "text": registry.excerpt_text(study), "record": study}
        title = re.search(r"(?is)<title[^>]*>(.*?)</title>", response.text)
        return {**page, "title": html_to_text(title.group(1)) if title else "",
                "text": html_to_text(response.text)[:MAX_PAGE_CHARS]}

    def _gemini(self, prompt: str, schema: dict | None = None) -> dict:
        config = {"responseMimeType": "application/json", "temperature": 0}
        if schema:
            config["responseSchema"] = schema
        response = self.http.post(
            GEMINI_URL, headers={"x-goog-api-key": require_key("GEMINI_API_KEY")},
            json={"contents": [{"parts": [{"text": prompt}]}], "generationConfig": config})
        response.raise_for_status()
        return json.loads(response.json()["candidates"][0]["content"]["parts"][0]["text"])
