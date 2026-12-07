"""The free checks against real public-route responses recorded on 2026-12-07."""
import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path

import httpx
import pytest

from src.checks import (ANSWER_PATH, CRAWLER_PATH, UNAVAILABLE, CheckError, InputError, PublicClient, parse_input,
                        run)

FIXTURES = Path(__file__).parent / "fixtures"


def fixture(name):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


async def no_sleep(_seconds):
    return None


class FakeOutput:
    def __init__(self):
        self.rows, self.report, self.messages = [], None, []

    async def push_rows(self, rows):
        self.rows.extend(rows)

    async def save_report(self, report):
        self.report = report

    async def status(self, message):
        self.messages.append(message)


def client(handler):
    return PublicClient(transport=httpx.MockTransport(handler), sleep=no_sleep)


def go(coro):
    return asyncio.run(coro)


def test_crawler_access_gives_one_row_per_crawler():
    seen = []

    def handler(request):
        seen.append(request)
        return httpx.Response(200, json=fixture("crawler_access.json"))

    output = FakeOutput()
    count = go(run(parse_input({"domain": "https://www.helpscout.com/pricing"}), client(handler), output))
    assert seen[0].url.path == CRAWLER_PATH and seen[0].url.params["domain"] == "www.helpscout.com"
    assert count == len(fixture("crawler_access.json")["crawlers"]) == len(output.rows)
    gpt = next(r for r in output.rows if r["crawler"] == "GPTBot")
    assert gpt == {"check": "crawler_access", "domain": "helpscout.com", "crawler": "GPTBot", "company": "OpenAI",
                   "purpose": "Training", "access": "allowed", "affects_citations": False,
                   "checked_at": fixture("crawler_access.json")["observed_at"]}
    assert output.messages == ["Every crawler that matters for AI answers is allowed."]
    assert output.report["domain"] == "helpscout.com"


def test_a_blocked_citation_crawler_is_called_out():
    result = fixture("crawler_access.json")
    for crawler in result["crawlers"]:
        if crawler["crawler"] in ("OAI-SearchBot", "ChatGPT-User"):
            crawler["access"] = "blocked"
    output = FakeOutput()
    go(run({"mode": "crawler_access", "domain": "helpscout.com"}, client(lambda r: httpx.Response(200, json=result)), output))
    assert output.messages == ["2 crawlers that matter for AI answers can't fully read the site."]


def test_one_blocked_citation_crawler_reads_in_the_singular():
    result = fixture("crawler_access.json")
    for crawler in result["crawlers"]:
        if crawler["crawler"] == "OAI-SearchBot":
            crawler["access"] = "blocked"
    output = FakeOutput()
    go(run({"mode": "crawler_access", "domain": "helpscout.com"}, client(lambda r: httpx.Response(200, json=result)), output))
    assert output.messages == ["1 crawler that matters for AI answers can't fully read the site."]


def test_an_answer_check_sends_only_the_fields_the_route_takes():
    seen = []

    def handler(request):
        seen.append(request)
        return httpx.Response(200, json=fixture("answer_check.json"))

    request = parse_input({"mode": "answer_check", "answer": "Help Scout is a strong pick (https://www.helpscout.com/).",
                           "business_url": "helpscout.com", "brand_name": "Help Scout",
                           "competitor_domains": ["zendesk.com", " "], "platform": "chatgpt"})
    output = FakeOutput()
    go(run(request, client(handler), output, now=lambda: datetime(2026, 12, 7, tzinfo=timezone.utc)))
    assert seen[0].url.path == ANSWER_PATH
    assert json.loads(seen[0].content) == {"answer": "Help Scout is a strong pick (https://www.helpscout.com/).",
                                           "business_url": "https://helpscout.com/", "brand_name": "Help Scout",
                                           "competitor_domains": ["zendesk.com"], "platform": "chatgpt"}
    assert output.rows == [{"check": "answer_check", "presence": "cited",
                            "business_links": ["https://www.helpscout.com/"],
                            "cited_sources": [{"url": "https://www.helpscout.com/", "domain": "helpscout.com",
                                               "type": "your own page"}],
                            "checked_at": "2026-12-07T00:00:00+00:00"}]
    assert output.messages == ["The answer links to the business."]


@pytest.mark.parametrize("raw, message", [
    ({}, "Enter the website"),
    ({"domain": "nope"}, "not a website address"),
    ({"mode": "answer_check", "business_url": "x.com"}, "Paste the AI answer"),
    ({"mode": "answer_check", "answer": "text"}, "Enter the business website"),
    ({"mode": "answer_check", "answer": "t", "business_url": "x.com", "competitor_domains": [f"c{i}.com" for i in range(11)]}, "up to 10"),
    ({"mode": "answer_check", "answer": "t", "business_url": "x.com", "platform": "bing"}, "Choose the AI platform"),
    ({"mode": "other"}, "Choose what to check"),
])
def test_bad_input_says_what_to_fix(raw, message):
    with pytest.raises(InputError, match=message):
        parse_input(raw)


def test_a_daily_limit_says_when_it_resets():
    limited = lambda r: httpx.Response(429, headers={"Retry-After": "7200"},  # noqa: E731
                                       json={"error": "destination_budget_exhausted", "retryable": False})
    with pytest.raises(CheckError, match="This website has reached today's free check limit. It resets in about 2 hours"):
        go(client(limited).crawler_access("helpscout.com"))
    overall = lambda r: httpx.Response(429, headers={"Retry-After": "60"},  # noqa: E731
                                       json={"error": "request_budget_exhausted", "retryable": False})
    with pytest.raises(CheckError, match="The free checker has reached today's limit"):
        go(client(overall).crawler_access("helpscout.com"))


def test_a_brief_outage_is_retried_and_a_lasting_one_reads_plainly():
    replies = [httpx.Response(503, headers={"Retry-After": "1"}, json={"error": "quota_store_unavailable"}),
               httpx.Response(200, json=fixture("crawler_access.json"))]
    assert go(client(lambda r: replies.pop(0)).crawler_access("helpscout.com"))["domain"] == "helpscout.com"
    down = lambda r: httpx.Response(503, json={"error": "quota_store_unavailable"})  # noqa: E731
    with pytest.raises(CheckError, match=UNAVAILABLE):
        go(client(down).crawler_access("helpscout.com"))
