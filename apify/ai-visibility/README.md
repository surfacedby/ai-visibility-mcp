# AI Visibility Checker: ChatGPT, Perplexity, Gemini

Check if ChatGPT, Perplexity and Gemini mention or cite your brand. Ask your own prompts live and get, for every answer, whether your site is cited or named, its position and the sources the AI cites. Or run a full AI visibility audit of a website with competitors and fixes.

AI assistants now answer the questions your buyers used to type into Google. This Actor shows you what they say about your brand: ask ChatGPT, Perplexity and Gemini the questions your customers ask, and see for every answer whether your website is cited, named or left out, where you appear, and which sources the AI used instead.

## What you can do with it

- **Track brand mentions in AI answers.** See if ChatGPT, Perplexity and Gemini name or link your business for the prompts that matter to you.
- **Find the sources AI cites.** Every answer comes with the pages it cited, so you know which review sites, lists and articles shape what AI says about your market.
- **Check your position.** When an answer cites you, you see how high your link sits among its sources.
- **Run a full AI visibility audit.** Give a website and get 10 buyer prompts written for it, the competitors AI recommends, the sources it cites, which AI crawlers can read the site and what to fix first.
- **Feed AI agents and workflows.** Results come back as clean rows you can send to Google Sheets, Make, Zapier, n8n or your own AI agent.

## How to use it

1. Enter your **website**, such as `yourbrand.com`.
2. Choose **Your prompts** and add the questions a buyer might ask, for example `best help desk software for a small support team`. Or choose **Full website audit**.
3. Pick the **AI platforms** to ask. All three are selected by default.
4. Run it. A prompt check usually finishes in one to two minutes; a full audit takes a few minutes.

Each prompt is asked live on each platform when you run the Actor, so you see today's answers, not a stored snapshot.

## What you get

One row for every prompt and AI platform:

| Field | What it tells you |
|---|---|
| `prompt` | The question that was asked |
| `platform` | `chatgpt`, `perplexity` or `gemini` |
| `presence` | `cited` (the answer links your site), `named` (it names your brand without a link), `considered` (your page was among the pages the AI read but not in the answer) or `missing` |
| `position` | Your link's place among the sources the answer cites (1 is first), when it cites you |
| `cited_sources` | The pages the answer cited, with titles |
| `answer` | The full answer text |
| `checked_at` | When the answer was collected |

Example row:

```json
{
  "domain": "helpscout.com",
  "prompt": "best help desk software for a small support team",
  "platform": "chatgpt",
  "presence": "cited",
  "position": 2,
  "cited_sources": [{"url": "https://www.helpscout.com/", "title": "Help Scout"}],
  "answer": "For a small support team, a few tools stand out...",
  "checked_at": "2026-12-06T17:45:36Z"
}
```

The full report is saved in the run's key-value store under `OUTPUT`: your Visibility Score, Brand Coverage, AI Mentions, results for each platform, and for a full audit the competitors AI recommends, the sources it cites most, AI crawler access and what to fix.

## Pricing

You pay only for checks that finish:

- **$0.15 per prompt** checked on the platforms you choose
- **$1.50 per full website audit**

If a check fails, you are not charged. Set a maximum cost per run in Apify and the Actor checks only as many prompts as that budget covers.

## Why the answers can differ from what you see

AI answers change from one conversation to the next, and by country and account. Each run records the answers given at that moment. Run the same prompts again over time to see the trend rather than relying on one answer.

## FAQ

**Is this GEO or AEO?** Yes. Generative engine optimization (GEO) and answer engine optimization (AEO) both start with knowing whether AI assistants mention and cite you. This Actor measures exactly that.

**Do I need a SurfacedBy account?** No. Apify runs the checks for you. If you want daily tracking, alerts and a dashboard, see [SurfacedBy](https://surfacedby.com/console).

**Can my AI agent use this?** Yes. Agents can call this Actor through the Apify API or the Apify MCP server, and the rows are easy for a model to read.

**Which AI crawlers can read my site?** Use the free [AI Crawler Checker](https://apify.com/surfacedby/ai-crawler-access-checker) to see which AI crawlers your robots.txt allows.

## Support

Questions or a result that looks wrong? Email support@surfacedby.com or open an issue on [GitHub](https://github.com/surfacedby/ai-visibility-mcp). Privacy: https://surfacedby.com/privacy. Terms: https://surfacedby.com/terms.
