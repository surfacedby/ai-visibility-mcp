"""The free checks: AI crawler access for a site, and an AI answer someone pastes.

Both call SurfacedBy's free public routes, which need no key. The routes have
daily allowances per site and overall; reaching one ends the run with the time
it resets, never a silent empty result.
"""
from __future__ import annotations

import asyncio
import logging
import math
import re
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable, Protocol
from urllib.parse import urlparse

import httpx

PUBLIC_ORIGIN = "https://api.surfacedby.com"
CRAWLER_PATH = "/api/v1/public/audit/ai-crawler-access"
ANSWER_PATH = "/api/v1/public/audit/answer-check"
PLATFORMS = ("chatgpt", "perplexity", "gemini", "claude", "ai_mode", "grok", "deepseek")
UNAVAILABLE = "The free checker is unavailable right now. Please try again in a few minutes."
_HOST = re.compile(r"^(?=.{1,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$")

logger = logging.getLogger(__name__)


class InputError(ValueError):
    """Input the Actor cannot run with; the message tells the person what to fix."""


class CheckError(Exception):
    """A failure with a message meant for the person who ran the Actor."""


def _host(value: object, field: str) -> str:
    text = str(value or "").strip().lower()
    if not text:
        raise InputError(f"Enter the {field}, such as yourbrand.com.")
    host = urlparse(text if "://" in text else f"https://{text}").hostname or ""
    if not _HOST.match(host):
        raise InputError(f"{str(value).strip()!r} is not a website address. Enter a domain such as yourbrand.com.")
    return host


def parse_input(raw: dict | None) -> dict:
    raw = raw or {}
    mode = raw.get("mode") or "crawler_access"
    if mode == "crawler_access":
        return {"mode": mode, "domain": _host(raw.get("domain"), "website")}
    if mode != "answer_check":
        raise InputError("Choose what to check: AI crawler access or an AI answer you paste.")
    answer = str(raw.get("answer") or "").strip()
    if not answer:
        raise InputError("Paste the AI answer to check.")
    business = str(raw.get("business_url") or "").strip()
    host = _host(business, "business website")
    request: dict[str, Any] = {
        "mode": mode,
        "answer": answer,
        "business_url": business if "://" in business else f"https://{host}/",
    }
    if brand := str(raw.get("brand_name") or "").strip():
        request["brand_name"] = brand
    competitors = [_host(c, "competitor website") for c in raw.get("competitor_domains") or [] if str(c).strip()]
    if len(competitors) > 10:
        raise InputError("Add up to 10 competitor websites.")
    if competitors:
        request["competitor_domains"] = competitors
    if platform := raw.get("platform"):
        if platform not in PLATFORMS:
            raise InputError("Choose the AI platform the answer came from, or leave it empty.")
        request["platform"] = platform
    return request


class PublicClient:
    def __init__(
        self,
        *,
        origin: str = PUBLIC_ORIGIN,
        transport: httpx.AsyncBaseTransport | None = None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._http = httpx.AsyncClient(
            base_url=origin, transport=transport, timeout=httpx.Timeout(60.0, connect=15.0),
            headers={"User-Agent": "surfacedby-apify-actor"},
        )
        self._sleep = sleep

    async def aclose(self) -> None:
        await self._http.aclose()

    async def _send(self, method: str, path: str, **kwargs: Any) -> dict:
        for attempt in (1, 2, 3):
            try:
                response = await self._http.request(method, path, **kwargs)
            except httpx.TransportError as exc:
                logger.warning("Free checker unreachable: %s", type(exc).__name__)
                if attempt == 3:
                    raise CheckError(UNAVAILABLE) from None
                await self._sleep(2.0 * attempt)
                continue
            if response.status_code == 200:
                return response.json()
            code = _error_code(response)
            if response.status_code == 429:
                raise CheckError(_limit_message(response))
            if response.status_code == 422:
                raise CheckError("The check was not run: the website address or answer was not accepted. Check the input and try again.")
            if response.status_code >= 500 and attempt < 3:
                await self._sleep(min(float(response.headers.get("Retry-After") or 2 * attempt), 60.0))
                continue
            logger.error("Free checker answered %s (%s)", response.status_code, code or "no code")
            raise CheckError(UNAVAILABLE)
        raise CheckError(UNAVAILABLE)  # pragma: no cover

    async def crawler_access(self, domain: str) -> dict:
        return await self._send("GET", CRAWLER_PATH, params={"domain": domain})

    async def answer_check(self, request: dict) -> dict:
        body = {k: v for k, v in request.items() if k != "mode"}
        return await self._send("POST", ANSWER_PATH, json=body)


def _error_code(response: httpx.Response) -> str:
    try:
        return str((response.json() or {}).get("error") or "")
    except ValueError:
        return ""


def _limit_message(response: httpx.Response) -> str:
    try:
        seconds = int(response.headers.get("Retry-After") or 0)
    except ValueError:
        seconds = 0
    when = f" It resets in about {max(1, math.ceil(seconds / 3600))} hours (at midnight UTC)." if seconds else ""
    if _error_code(response) == "destination_budget_exhausted":
        return "This website has reached today's free check limit." + when
    return "The free checker has reached today's limit." + when


class Output(Protocol):
    async def push_rows(self, rows: list[dict]) -> None: ...
    async def save_report(self, report: dict) -> None: ...
    async def status(self, message: str) -> None: ...


def crawler_rows(result: dict) -> list[dict]:
    return [{
        "check": "crawler_access",
        "domain": result.get("domain"),
        "crawler": c.get("crawler"),
        "company": c.get("company"),
        "purpose": c.get("purpose_label") or c.get("purpose"),
        "access": c.get("access"),
        "affects_citations": c.get("affects_citations"),
        "checked_at": result.get("observed_at"),
    } for c in result.get("crawlers") or []]


def answer_row(result: dict, checked_at: str) -> dict:
    return {
        "check": "answer_check",
        "presence": result.get("presence"),
        "business_links": [c.get("url") for c in result.get("business_citations") or []],
        "cited_sources": [{"url": s.get("url"), "domain": s.get("domain"), "type": s.get("source_type_label")}
                          for s in result.get("cited_sources") or []],
        "checked_at": checked_at,
    }


async def run(request: dict, client: PublicClient, output: Output, *, now: Callable[[], datetime] | None = None) -> int:
    if request["mode"] == "crawler_access":
        result = await client.crawler_access(request["domain"])
        rows = crawler_rows(result)
        blocked = sum(1 for r in rows if r["affects_citations"] and r["access"] in ("blocked", "restricted"))
        summary = (f"{blocked} crawler{' that matters' if blocked == 1 else 's that matter'} for AI answers can't fully read the site."
                   if blocked else "Every crawler that matters for AI answers is allowed.")
    else:
        result = await client.answer_check(request)
        stamp = (now or (lambda: datetime.now(timezone.utc)))().isoformat()
        rows = [answer_row(result, stamp)]
        summary = {"cited": "The answer links to the business.",
                   "named": "The answer names the business without linking to it.",
                   }.get(result.get("presence"), "The answer does not name or link the business.")
    await output.save_report(result)
    await output.push_rows(rows)
    await output.status(summary)
    return len(rows)
