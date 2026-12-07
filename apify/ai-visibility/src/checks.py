"""What one run does, kept apart from the Apify runtime so it can be tested.

A run reads its input, works out how many prompts the person's spending limit
pays for, starts one SurfacedBy check, waits for it, writes one dataset row per
prompt and AI platform, saves the full report, and only then charges: one
``prompt-checked`` event per prompt that came back with an answer, or one
``audit-completed`` event for a finished audit. A check that fails, is
cancelled or returns no answer for a prompt charges nothing for it.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Protocol
from urllib.parse import urlparse

from .console import CheckError, ConsoleClient

PLATFORMS = ("chatgpt", "perplexity", "gemini")
MAX_PROMPTS = 50
MAX_PROMPT_CHARS = 300
PROMPT_EVENT = "prompt-checked"
AUDIT_EVENT = "audit-completed"
# Long enough for a full audit; the person is never charged for a timeout.
CHECK_TIMEOUT_SECONDS = 15 * 60
_HOST = re.compile(r"^(?=.{1,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$")


class InputError(ValueError):
    """Input the Actor cannot run with; the message tells the person what to fix."""


@dataclass(frozen=True)
class CheckRequest:
    mode: str
    domain: str
    prompts: tuple[str, ...]
    platforms: tuple[str, ...]


def _domain(value: object) -> str:
    text = str(value or "").strip().lower()
    if not text:
        raise InputError("Enter the website to check, such as yourbrand.com.")
    host = urlparse(text if "://" in text else f"https://{text}").hostname or ""
    host = host.removeprefix("www.") if host.count(".") > 1 else host
    if not _HOST.match(host):
        raise InputError(f"{str(value).strip()!r} is not a website address. Enter a domain such as yourbrand.com.")
    return host


def parse_input(raw: dict | None) -> CheckRequest:
    raw = raw or {}
    mode = raw.get("mode") or "prompt_check"
    if mode not in ("prompt_check", "audit"):
        raise InputError("Choose what to check: your prompts or a full website audit.")
    domain = _domain(raw.get("domain"))
    platforms = tuple(dict.fromkeys(str(p).strip().lower() for p in (raw.get("platforms") or PLATFORMS)))
    if unknown := [p for p in platforms if p not in PLATFORMS]:
        raise InputError(f"Unknown AI platform: {', '.join(unknown)}. Choose from ChatGPT, Perplexity and Gemini.")
    if not platforms:
        raise InputError("Choose at least one AI platform.")
    prompts: tuple[str, ...] = ()
    if mode == "prompt_check":
        seen: dict[str, None] = {}
        for item in raw.get("prompts") or []:
            text = " ".join(str(item).split())
            if not text:
                continue
            if len(text) > MAX_PROMPT_CHARS:
                raise InputError(f"Each prompt can be up to {MAX_PROMPT_CHARS} characters. Shorten: {text[:60]}...")
            seen.setdefault(text, None)
        prompts = tuple(seen)
        if not prompts:
            raise InputError("Add at least one prompt, such as: best help desk software for a small support team.")
        if len(prompts) > MAX_PROMPTS:
            raise InputError(f"Up to {MAX_PROMPTS} prompts per run. Split the rest into another run.")
    return CheckRequest(mode=mode, domain=domain, prompts=prompts, platforms=platforms)


class Charger(Protocol):
    def affordable(self, event: str) -> int | None:
        """How many of ``event`` the run's spending limit still covers; None when unlimited."""

    async def charge(self, event: str, *, key: str) -> None:
        """Charge one ``event``; a repeat with the same key charges nothing."""


class Output(Protocol):
    async def push_rows(self, rows: list[dict]) -> None: ...
    async def save_report(self, report: dict) -> None: ...
    async def status(self, message: str) -> None: ...


def within_budget(request: CheckRequest, charger: Charger) -> tuple[CheckRequest, str | None]:
    """The request trimmed to what the spending limit pays for, and a note when trimmed."""
    if request.mode == "audit":
        affordable = charger.affordable(AUDIT_EVENT)
        if affordable is not None and affordable < 1:
            raise InputError("Your maximum cost per run is below the price of a full audit. Raise it and run again.")
        return request, None
    affordable = charger.affordable(PROMPT_EVENT)
    if affordable is None or affordable >= len(request.prompts):
        return request, None
    if affordable < 1:
        raise InputError("Your maximum cost per run is below the price of one prompt. Raise it and run again.")
    kept = request.prompts[:affordable]
    note = f"Your maximum cost per run covers {affordable} of {len(request.prompts)} prompts, so only the first {affordable} were checked."
    return CheckRequest(request.mode, request.domain, kept, request.platforms), note


def answer_rows(domain: str, scan_id: str, answers: list[dict]) -> list[dict]:
    rows = []
    for answer in answers:
        position = answer.get("citation_position")
        rows.append({
            "domain": domain,
            "prompt": answer.get("prompt"),
            "platform": answer.get("platform"),
            "presence": answer.get("presence"),
            "position": int(position) if isinstance(position, (int, float)) and float(position).is_integer() else position,
            "cited_sources": [{"url": c.get("url"), "title": c.get("title")} for c in answer.get("citations") or []],
            "answer": answer.get("answer_text"),
            "checked_at": answer.get("captured_at") or answer.get("observed_at"),
            "check_id": scan_id,
        })
    return rows


def answered_prompts(answers: list[dict]) -> list[str]:
    """Prompts with at least one collected answer, in first-seen order: the ones the person pays for."""
    answered: dict[str, None] = {}
    for answer in answers:
        if answer.get("status") != "missing_observation" and answer.get("answer_text") and answer.get("prompt"):
            answered.setdefault(answer["prompt"], None)
    return list(answered)


def _report(check: dict, request: CheckRequest) -> dict:
    """The check as the API returned it, minus the ids only the service uses."""
    report = dict(check)
    report.pop("domain_id", None)
    report.pop("market_basis", None)
    if isinstance(report.get("report"), dict):
        inner = dict(report["report"])
        inner.pop("domain_id", None)
        if isinstance(inner.get("headline"), dict):
            inner["headline"] = {k: v for k, v in inner["headline"].items() if k != "market_basis"}
        report["report"] = inner
    report["mode"] = request.mode
    report["domain"] = request.domain
    return report


async def run(request: CheckRequest, client: ConsoleClient, charger: Charger, output: Output, *, run_key: str) -> dict:
    request, note = within_budget(request, charger)
    if note:
        await output.status(note)
    scan_id, check = await client.start_check(
        domain=request.domain,
        prompts=list(request.prompts) if request.mode == "prompt_check" else None,
        platforms=list(request.platforms),
        request_key=f"apify-{run_key}",
    )
    await output.status("Asking the AI platforms. This usually takes one to two minutes.")
    if check is None:
        check = await client.wait_for_check(scan_id, timeout_seconds=CHECK_TIMEOUT_SECONDS)
    if check.get("status") != "completed":
        reason = check.get("error_message") or "The check could not be completed."
        raise CheckError(f"{reason} You were not charged.")

    answers = await client.answers(scan_id)
    await output.save_report(_report(check, request))
    rows = answer_rows(request.domain, scan_id, answers)
    charged = 0
    if request.mode == "audit":
        await output.push_rows(rows)
        await charger.charge(AUDIT_EVENT, key=f"{scan_id}:audit")
        charged = 1
    else:
        answered = set(answered_prompts(answers))
        for index, prompt in enumerate(request.prompts):
            await output.push_rows([row for row in rows if row["prompt"] == prompt])
            if prompt in answered:
                await charger.charge(PROMPT_EVENT, key=f"{scan_id}:prompt:{index}")
                charged += 1
    summary = check.get("visibility_score")
    await output.status(
        f"Done: {len(rows)} answers checked" + (f", Visibility Score {summary}" if summary is not None else "") + "."
    )
    return {"scan_id": scan_id, "rows": len(rows), "charged": charged}
