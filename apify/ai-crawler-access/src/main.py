"""Apify entry point: connects the free checks to the Apify runtime."""
from __future__ import annotations

from apify import Actor

from .checks import CheckError, InputError, PublicClient, parse_input, run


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
        client = PublicClient()
        try:
            await run(request, client, ApifyOutput())
        except CheckError as exc:
            await Actor.fail(status_message=str(exc))
        finally:
            await client.aclose()
