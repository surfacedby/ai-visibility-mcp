"""A small client for the three SurfacedBy Console API calls this Actor makes.

Start a check (POST /scans), wait for it to finish (GET /scans/{id} with
``Prefer: wait``), then page through its answers (GET /scans/{id}/observations).
Every failure becomes a ``CheckError`` whose message is safe to show the person
who ran the Actor; the API key and the service's own error details stay out of it.
"""
from __future__ import annotations

import asyncio
import logging
import time
from typing import Any, Awaitable, Callable

import httpx

DEFAULT_BASE_URL = "https://api.surfacedby.com/api/v1/console"
TERMINAL_STATUSES = frozenset({"completed", "failed", "cancelled"})
# The longest wait the API honours on one request; the client re-asks until done.
WAIT_SECONDS = 60
# Statuses worth a retry: rate limits, and the service being briefly unavailable.
_RETRY_STATUSES = frozenset({429, 500, 502, 503, 504})
_MAX_ATTEMPTS = 4
_MAX_RETRY_AFTER = 60.0

SERVICE_UNAVAILABLE = "The AI visibility service is unavailable right now. Please try again in a few minutes."

logger = logging.getLogger(__name__)


class CheckError(Exception):
    """A failure with a message meant for the person who ran the Actor."""


def _problem(response: httpx.Response) -> dict:
    try:
        body = response.json()
    except ValueError:
        return {}
    return body if isinstance(body, dict) else {}


def _error_for(response: httpx.Response) -> CheckError:
    problem = _problem(response)
    slug = str(problem.get("type", "")).rsplit("#", 1)[-1]
    status = response.status_code
    if status == 409 and slug == "scan_already_running":
        return CheckError("A check for this website is already running. Wait a few minutes, then run the Actor again.")
    if status == 422:
        detail = problem.get("detail") or problem.get("title")
        return CheckError(f"The check was not started: {detail}" if detail else "The check was not started: the input was not accepted.")
    if status == 404:
        return CheckError("The check could not be found.")
    # 401, 402, 403 and anything else are about this Actor's service account,
    # not the person's input: log the code for the maintainer, show a plain message.
    logger.error("SurfacedBy Console answered %s (%s)", status, slug or "no problem type")
    return CheckError(SERVICE_UNAVAILABLE)


class ConsoleClient:
    def __init__(
        self,
        api_key: str,
        *,
        base_url: str = DEFAULT_BASE_URL,
        transport: httpx.AsyncBaseTransport | None = None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if not api_key:
            raise CheckError(SERVICE_UNAVAILABLE)
        self._http = httpx.AsyncClient(
            base_url=base_url,
            transport=transport,
            headers={"X-API-Key": api_key, "User-Agent": "surfacedby-apify-actor"},
            # A held request can last the full wait window plus a margin.
            timeout=httpx.Timeout(WAIT_SECONDS + 30.0, connect=15.0),
        )
        self._sleep = sleep
        self._clock = clock

    async def aclose(self) -> None:
        await self._http.aclose()

    async def _send(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        for attempt in range(1, _MAX_ATTEMPTS + 1):
            try:
                response = await self._http.request(method, path, **kwargs)
            except httpx.TransportError as exc:
                if attempt == _MAX_ATTEMPTS:
                    logger.error("SurfacedBy Console unreachable: %s", type(exc).__name__)
                    raise CheckError(SERVICE_UNAVAILABLE) from None
                await self._sleep(2.0 * attempt)
                continue
            if response.status_code in _RETRY_STATUSES and attempt < _MAX_ATTEMPTS:
                try:
                    delay = float(response.headers.get("Retry-After", 2.0 * attempt))
                except ValueError:
                    delay = 2.0 * attempt
                await self._sleep(min(max(delay, 1.0), _MAX_RETRY_AFTER))
                continue
            return response
        raise CheckError(SERVICE_UNAVAILABLE)  # pragma: no cover - the loop always returns or raises

    async def start_check(
        self, *, domain: str, prompts: list[str] | None, platforms: list[str], request_key: str,
    ) -> tuple[str, dict | None]:
        """Start a check and return its id, plus the finished check when the
        service already waited for it. ``request_key`` makes a retried start
        (an Actor restart) return the same check instead of a second one."""
        body: dict[str, Any] = {"domain": domain, "platforms": platforms}
        if prompts:
            body["keywords"] = prompts
        response = await self._send(
            "POST", "/scans", json=body,
            headers={"Idempotency-Key": request_key, "Prefer": f"wait={WAIT_SECONDS}"},
        )
        if response.status_code not in (200, 201, 202):
            raise _error_for(response)
        data = (response.json() or {}).get("data") or {}
        scan_id = data.get("scan_id") or data.get("id")
        if not scan_id:
            logger.error("SurfacedBy Console accepted a check without an id")
            raise CheckError(SERVICE_UNAVAILABLE)
        finished = data if data.get("status") in TERMINAL_STATUSES else None
        return str(scan_id), finished

    async def wait_for_check(self, scan_id: str, *, timeout_seconds: float) -> dict:
        """The check once it is completed, failed or cancelled."""
        deadline = self._clock() + timeout_seconds
        while True:
            response = await self._send("GET", f"/scans/{scan_id}", headers={"Prefer": f"wait={WAIT_SECONDS}"})
            if response.status_code != 200:
                raise _error_for(response)
            check = (response.json() or {}).get("data") or {}
            if check.get("status") in TERMINAL_STATUSES:
                return check
            if self._clock() >= deadline:
                raise CheckError("The check is taking longer than expected. You were not charged; please run the Actor again later.")
            # The service already held the request; a short pause covers a
            # response that came back early without the wait applied.
            await self._sleep(5.0)

    async def answers(self, scan_id: str, *, page_size: int = 200) -> list[dict]:
        """Every answer the check collected, across pages."""
        rows: list[dict] = []
        cursor: str | None = None
        while True:
            params: dict[str, Any] = {"page_size": page_size}
            if cursor:
                params["cursor"] = cursor
            response = await self._send("GET", f"/scans/{scan_id}/observations", params=params)
            if response.status_code != 200:
                raise _error_for(response)
            body = response.json() or {}
            rows.extend(body.get("data") or [])
            meta = body.get("meta") or {}
            cursor = meta.get("next_cursor")
            if not meta.get("has_more") or not cursor:
                return rows
