# Free AI Crawler Checker: GPTBot, ClaudeBot & More

Free check of which AI crawlers a website lets in, such as GPTBot, OAI-SearchBot, ClaudeBot and PerplexityBot, and what to change so AI search can read and cite it. It also checks whether an AI answer you paste names or links a business, and which sources it cites.

If AI crawlers cannot read your site, AI assistants like ChatGPT, Claude and Perplexity cannot quote it or link to it. This free Actor reads a website's robots.txt and home page and tells you, crawler by crawler, which AI bots are allowed in, which are blocked, and which of them matter for showing up in AI answers.

## What it checks

- **AI crawler access in robots.txt** for the main AI crawlers, including GPTBot, OAI-SearchBot, ChatGPT-User, ClaudeBot, Claude-SearchBot, PerplexityBot, Perplexity-User and Google-Extended.
- **What each crawler is for:** training a model, indexing pages for AI search, or fetching a page live when someone asks a question. Blocking a training crawler does not stop AI search from citing you; blocking a search or live crawler usually does.
- **What to fix,** with copy-ready robots.txt lines when something important is blocked.
- **AI answer check:** paste an answer from ChatGPT, Perplexity or another assistant and see whether it names your business, links to your site, and which sources it cites.

## How to use it

**Crawler access:** choose **AI crawler access for a website**, enter a domain such as `yourbrand.com` and run it. You get one row per AI crawler.

**Answer check:** choose **An AI answer you paste**, paste the answer text and enter your business website. Add your brand name if it differs from the domain, and competitor domains if you want their links told apart from yours.

## What you get

Crawler access, one row per crawler:

| Field | What it tells you |
|---|---|
| `crawler` | The crawler's name, such as GPTBot |
| `company` | Who runs it |
| `purpose` | Training, Search indexing or Live citation |
| `access` | `allowed`, `restricted` (some pages blocked), `blocked`, or `unknown` when robots.txt could not be read |
| `affects_citations` | Whether blocking it can keep you out of AI answers |

Answer check, one row with `presence` (`cited`, `named` or `not_observed`), the links that point to your business and every source the answer cites.

The full result, including the robots.txt status and suggested fixes, is saved in the run's key-value store under `OUTPUT`.

## Pricing

Free. Each website can be checked a limited number of times a day; if you reach the limit, the Actor tells you when you can run it again.

## Want to know if AI actually mentions you?

This Actor checks whether AI crawlers can read your site. To see whether ChatGPT, Perplexity and Gemini actually mention or cite your brand, use the [AI Visibility Checker](https://apify.com/surfacedby/ai-visibility-brand-mentions), or track it daily with [SurfacedBy](https://surfacedby.com/tools/free-ai-visibility-mcp).

These checks are also free as an MCP server for Claude, ChatGPT and other AI assistants: `https://api.surfacedby.com/api/v1/mcp/public/`, and as plain HTTP routes at `https://api.surfacedby.com`.

## Support

Questions or a result that looks wrong? Open an issue on [GitHub](https://github.com/surfacedby/ai-visibility-mcp). Privacy: https://surfacedby.com/privacy. Terms: https://surfacedby.com/terms.
