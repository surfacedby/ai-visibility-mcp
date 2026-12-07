"""Run logic against real SurfacedBy Console responses recorded on 2026-12-06/07."""
import asyncio
import copy
import json
from pathlib import Path

import httpx
import pytest

from src.checks import (AUDIT_EVENT, PROMPT_EVENT, CheckRequest, InputError, answered_prompts, parse_input, run,
                        within_budget)
from src.console import SERVICE_UNAVAILABLE, CheckError, ConsoleClient

FIXTURES = Path(__file__).parent / "fixtures"
PROMPT = "best help desk software for a small support team"


def fixture(name):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


# The id a real start returned (recorded by replaying the start with its key).
SCAN_ID = fixture("post_accepted.json")["data"]["scan_id"]


async def no_sleep(_seconds):
    return None


class FakeCharger:
    def __init__(self, limit=None):
        self.limit = limit
        self.charges = []

    def affordable(self, event):
        return self.limit

    async def charge(self, event, *, key):
        if key not in [k for _, k in self.charges]:
            self.charges.append((event, key))


class FakeOutput:
    def __init__(self):
        self.rows, self.report, self.messages = [], None, []

    async def push_rows(self, rows):
        self.rows.extend(rows)

    async def save_report(self, report):
        self.report = report

    async def status(self, message):
        self.messages.append(message)


def console(handler):
    return ConsoleClient("sk_live_test", transport=httpx.MockTransport(handler), sleep=no_sleep)


def accepted():
    return httpx.Response(202, json=fixture("post_accepted.json"))


def live_api(check="get_scan_completed.json", answers="observations.json", start=accepted, seen=None):
    def handler(request):
        if seen is not None:
            seen.append(request)
        if request.method == "POST" and request.url.path.endswith("/scans"):
            return start()
        if request.url.path.endswith("/observations"):
            return httpx.Response(200, json=fixture(answers))
        return httpx.Response(200, json=fixture(check))
    return handler


def go(coro):
    return asyncio.run(coro)


# ------------------------------------------------------------------ input

def test_a_url_becomes_its_domain_and_prompts_are_cleaned():
    request = parse_input({"domain": "https://www.HelpScout.com/pricing", "prompts": ["  best  crm ", "best crm", ""]})
    assert request.domain == "helpscout.com"
    assert request.prompts == ("best crm",)
    assert request.platforms == ("chatgpt", "perplexity", "gemini")


@pytest.mark.parametrize("raw, message", [
    ({}, "Enter the website"),
    ({"domain": "not a site"}, "not a website address"),
    ({"domain": "helpscout.com"}, "Add at least one prompt"),
    ({"domain": "helpscout.com", "prompts": ["x" * 301]}, "up to 300 characters"),
    ({"domain": "helpscout.com", "prompts": [f"p{i}" for i in range(51)]}, "Up to 50 prompts"),
    ({"domain": "helpscout.com", "prompts": ["p"], "platforms": ["claude"]}, "Unknown AI platform"),
    ({"domain": "helpscout.com", "mode": "other"}, "Choose what to check"),
])
def test_bad_input_says_what_to_fix(raw, message):
    with pytest.raises(InputError, match=message):
        parse_input(raw)


def test_an_audit_needs_no_prompts():
    assert parse_input({"domain": "helpscout.com", "mode": "audit"}).prompts == ()


# ----------------------------------------------------------------- budget

def test_prompts_are_trimmed_to_the_spending_limit():
    request = parse_input({"domain": "helpscout.com", "prompts": ["a", "b", "c"]})
    trimmed, note = within_budget(request, FakeCharger(limit=2))
    assert trimmed.prompts == ("a", "b")
    assert "covers 2 of 3" in note


def test_a_limit_below_one_prompt_or_one_audit_stops_before_any_check():
    with pytest.raises(InputError, match="below the price of one prompt"):
        within_budget(parse_input({"domain": "helpscout.com", "prompts": ["a"]}), FakeCharger(limit=0))
    with pytest.raises(InputError, match="below the price of a full audit"):
        within_budget(parse_input({"domain": "helpscout.com", "mode": "audit"}), FakeCharger(limit=0))


def test_no_limit_keeps_every_prompt():
    request = parse_input({"domain": "helpscout.com", "prompts": ["a", "b"]})
    assert within_budget(request, FakeCharger(limit=None)) == (request, None)


def test_a_trimmed_run_never_asks_the_service_for_more_than_it_can_charge():
    seen = []
    request = parse_input({"domain": "helpscout.com", "prompts": [PROMPT, "another prompt"]})
    go(run(request, console(live_api(seen=seen)), FakeCharger(limit=1), FakeOutput(), run_key="r1"))
    body = json.loads(seen[0].content)
    assert body["keywords"] == [PROMPT]


# --------------------------------------------------------------- charging

def test_each_answered_prompt_is_charged_once_after_the_check_completes():
    charger, output = FakeCharger(), FakeOutput()
    request = parse_input({"domain": "helpscout.com", "prompts": [PROMPT]})
    result = go(run(request, console(live_api()), charger, output, run_key="r1"))
    assert charger.charges == [(PROMPT_EVENT, f"{SCAN_ID}:prompt:0")]
    assert result["charged"] == 1
    assert len(output.rows) == 3  # one row per platform
    assert {r["platform"] for r in output.rows} == {"chatgpt", "perplexity", "gemini"}
    chatgpt = next(r for r in output.rows if r["platform"] == "chatgpt")
    assert chatgpt["presence"] == "cited" and isinstance(chatgpt["position"], int)
    assert output.report["status"] == "completed" and "domain_id" not in output.report
    assert "domain_id" not in output.report["report"] and "market_basis" not in output.report["report"]["headline"]


def test_a_prompt_with_no_collected_answer_is_not_charged():
    answers = fixture("observations.json")
    for row in answers["data"]:
        row["status"], row["answer_text"], row["presence"] = "missing_observation", None, None
    assert answered_prompts(answers["data"]) == []

    def handler(request):
        if request.method == "POST":
            return accepted()
        if request.url.path.endswith("/observations"):
            return httpx.Response(200, json=answers)
        return httpx.Response(200, json=fixture("get_scan_completed.json"))

    charger = FakeCharger()
    go(run(parse_input({"domain": "helpscout.com", "prompts": [PROMPT]}), console(handler), charger, FakeOutput(), run_key="r"))
    assert charger.charges == []


def test_a_failed_check_charges_nothing_and_explains_why():
    charger, output = FakeCharger(), FakeOutput()
    with pytest.raises(CheckError, match="blocked our crawler.*You were not charged"):
        go(run(parse_input({"domain": "canva.com", "mode": "audit"}), console(live_api(check="get_scan_failed.json")),
               charger, output, run_key="r"))
    assert charger.charges == [] and output.rows == []


def test_a_finished_audit_is_charged_once():
    charger = FakeCharger()
    go(run(parse_input({"domain": "helpscout.com", "mode": "audit"}), console(live_api()), charger, FakeOutput(), run_key="r"))
    assert charger.charges == [(AUDIT_EVENT, f"{SCAN_ID}:audit")]


def test_a_check_the_service_already_finished_is_not_waited_for_again():
    seen = []
    finished = fixture("get_scan_completed.json")
    go(run(parse_input({"domain": "helpscout.com", "prompts": [PROMPT]}),
           console(live_api(start=lambda: httpx.Response(200, json=finished), seen=seen)),
           FakeCharger(), FakeOutput(), run_key="r"))
    assert not [r for r in seen if r.method == "GET" and r.url.path.endswith(finished["data"]["id"])]


# ------------------------------------------------------------ the client

def test_the_start_is_idempotent_and_asks_the_service_to_wait():
    seen = []
    go(console(live_api(seen=seen)).start_check(domain="helpscout.com", prompts=[PROMPT],
                                                platforms=["chatgpt"], request_key="apify-run-1"))
    assert seen[0].headers["Idempotency-Key"] == "apify-run-1"
    assert seen[0].headers["Prefer"] == "wait=60"
    assert seen[0].headers["X-API-Key"] == "sk_live_test"


def test_answers_are_read_across_pages():
    full = fixture("observations.json")
    first = fixture("observations_p1.json")
    second = {"data": full["data"][2:], "meta": {"has_more": False, "next_cursor": None}}
    cursors = []

    def handler(request):
        cursors.append(request.url.params.get("cursor"))
        return httpx.Response(200, json=second if request.url.params.get("cursor") else first)

    rows = go(console(handler).answers(SCAN_ID))
    assert len(rows) == 3 and cursors == [None, first["meta"]["next_cursor"]]


def test_a_running_check_is_polled_until_it_finishes():
    running = copy.deepcopy(fixture("get_scan_completed.json"))
    running["data"]["status"], running["data"]["report"] = "running", None
    replies = [running, running, fixture("get_scan_completed.json")]
    check = go(console(lambda request: httpx.Response(200, json=replies.pop(0))).wait_for_check(SCAN_ID, timeout_seconds=900))
    assert check["status"] == "completed" and replies == []


def test_a_check_that_never_finishes_times_out_without_charging():
    running = copy.deepcopy(fixture("get_scan_completed.json"))
    running["data"]["status"] = "running"
    ticks = iter(range(0, 10_000, 100))
    client = ConsoleClient("k", transport=httpx.MockTransport(lambda r: httpx.Response(200, json=running)),
                           sleep=no_sleep, clock=lambda: next(ticks))
    with pytest.raises(CheckError, match="taking longer than expected. You were not charged"):
        go(client.wait_for_check(SCAN_ID, timeout_seconds=300))


@pytest.mark.parametrize("status, body, message", [
    (422, "post_invalid.json", "The check was not started: Pass either"),
    (404, "get_scan_404.json", "could not be found"),
    (401, "get_scan_401.json", SERVICE_UNAVAILABLE),
])
def test_service_errors_become_plain_messages(status, body, message):
    handler = lambda request: httpx.Response(status, json=fixture(body))  # noqa: E731
    with pytest.raises(CheckError) as caught:
        go(console(handler).start_check(domain="x.com", prompts=None, platforms=["chatgpt"], request_key="k"))
    assert message in str(caught.value)
    assert "sk_live" not in str(caught.value)


def test_a_busy_domain_and_an_empty_service_wallet_read_plainly():
    busy = {"type": "https://docs.surfacedby.com/v1/api/errors#scan_already_running", "status": 409}
    empty = {"type": "https://docs.surfacedby.com/v1/api/errors#insufficient_credits", "status": 402}
    for status, body, message in ((409, busy, "already running"), (402, empty, SERVICE_UNAVAILABLE)):
        with pytest.raises(CheckError, match=message):
            go(console(lambda r, s=status, b=body: httpx.Response(s, json=b)).start_check(
                domain="x.com", prompts=None, platforms=["chatgpt"], request_key="k"))


def test_rate_limits_are_retried_after_the_wait_the_service_names():
    waits, replies = [], [httpx.Response(429, headers={"Retry-After": "7"}, json={}), accepted()]

    async def record(seconds):
        waits.append(seconds)

    client = ConsoleClient("k", transport=httpx.MockTransport(lambda r: replies.pop(0)), sleep=record)
    scan_id, _ = go(client.start_check(domain="x.com", prompts=None, platforms=["chatgpt"], request_key="k"))
    assert scan_id == SCAN_ID and waits == [7.0]


def test_a_missing_key_is_a_plain_message():
    with pytest.raises(CheckError, match=SERVICE_UNAVAILABLE):
        ConsoleClient("")


def test_request_dataclass_is_immutable():
    request = CheckRequest("audit", "x.com", (), ("chatgpt",))
    with pytest.raises(Exception):
        request.mode = "prompt_check"  # type: ignore[misc]
