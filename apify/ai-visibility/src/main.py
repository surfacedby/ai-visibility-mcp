"""Apify entry point: connects the run logic to the Apify runtime."""
from __future__ import annotations

import os
import uuid

from apify import Actor

from .checks import InputError, parse_input, run
from .console import CheckError, ConsoleClient


class ApifyCharger:
    def affordable(self, event: str) -> int | None:
        return Actor.get_charging_manager().calculate_max_event_charge_count_within_limit(event)

    async def charge(self, event: str, *, key: str) -> None:
        await Actor.charge(event_name=event, idempotency_key=key)


class ApifyOutput:
    async def push_rows(self, rows: list[dict]) -> None:
        if rows:
            await Actor.push_data(rows)

    async def save_report(self, report: dict) -> None:
        await Actor.set_value("OUTPUT", report)

    async def status(self, message: str) -> None:
        await Actor.set_status_message(message)


async def main() -> None:
    async with Actor:
        try:
            request = parse_input(await Actor.get_input())
        except InputError as exc:
            await Actor.fail(status_message=str(exc))
            return
        # The run id keeps a restarted run on the same check instead of a second one.
        run_key = Actor.configuration.actor_run_id or str(uuid.uuid4())
        client = None
        try:
            client = ConsoleClient(os.environ.get("SURFACEDBY_API_KEY", ""))
            result = await run(request, client, ApifyCharger(), ApifyOutput(), run_key=run_key)
            Actor.log.info("Check %s: %s rows, %s charged", result["scan_id"], result["rows"], result["charged"])
        except (CheckError, InputError) as exc:
            await Actor.fail(status_message=str(exc))
        finally:
            if client is not None:
                await client.aclose()
