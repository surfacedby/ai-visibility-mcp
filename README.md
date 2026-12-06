# ai-visibility-mcp

Find gaps in public business information, compare competitors and check supplied AI answers against website evidence. Free and hosted, with no account or API key.

Connect it to Claude, Cursor, Grok, Perplexity, VS Code or any MCP client, ask for an AI visibility audit of your website, and your assistant works through a complete, ordered audit:

- **Plan the audit.** A step-by-step checklist: read the site, check crawler access, build the buyer questions, find the real competitors and the third-party sources AI leans on, weigh the evidence, then deliver prioritized, evidence-linked fixes.
- **Inspect the evidence on website pages.** Products, prices, policies, comparison tables and structured business data, from up to five public pages at once. Extraction does not run JavaScript. Technical observations are supporting evidence, not automatically problems for the business.
- **Check AI crawler access.** Which AI crawlers your robots.txt allows, restricts or blocks, what that means for ChatGPT, Perplexity, Gemini, Claude and Google AI Mode, whether a security challenge answers ordinary requests, and the exact fix.
- **Check whether a supplied AI answer cites or names you.** See the business mentions and linked citations present in that text, and the type of each linked source. Copying an answer can lose links. The tool cannot explain why a model included or omitted a business; factual verification requires separate page evidence.
- **See where AI platforms get their answers.** The mix of sources each AI platform cites and recent shifts, from SurfacedBy's published [AI Search Index](https://surfacedby.com/ai-search-index), with links to the research behind each finding.

Your assistant develops recommendations from SurfacedBy's page evidence and published research. The connector does not query AI models, measure live brand rankings or independently test whether AI recommends a business. Published AI Search Index figures are pooled across brands, not measurements of the website being audited.

```
https://api.surfacedby.com/api/v1/mcp/public/
```

Transport: Streamable HTTP. Authentication: none. The same tools are also available as [plain HTTP routes](#plain-http). Setup for every client: [https://surfacedby.com/tools/free-ai-visibility-mcp](https://surfacedby.com/tools/free-ai-visibility-mcp).

## Install

### Claude Code

```bash
claude mcp add --transport http surfacedby-ai-visibility https://api.surfacedby.com/api/v1/mcp/public/
```

### Claude (claude.ai and desktop)

Go to Customize > Connectors, click **+ Add**, then **Add custom connector**. Name it `SurfacedBy AI Visibility`, paste the URL above, and choose **No sign in**. Turn it on in a chat from **+ > Connectors**.

On Team and Enterprise plans an Owner adds it under Organization settings > Connectors first. The Free plan allows one custom connector.

### Cursor and Grok

This repository is a plugin: it bundles the connector and the audit method as a skill. Install it from the plugin marketplace once it is listed, or add the connector yourself in `~/.cursor/mcp.json` (or `.cursor/mcp.json` in a project):

```json
{
  "mcpServers": {
    "surfacedby-ai-visibility": {
      "url": "https://api.surfacedby.com/api/v1/mcp/public/"
    }
  }
}
```

### Perplexity

Upload a ZIP of this repository as a custom plugin, or add a custom connector with the URL above and authentication set to **None**.

### VS Code

Add to `.vscode/mcp.json`:

```json
{
  "servers": {
    "surfacedby-ai-visibility": {
      "type": "http",
      "url": "https://api.surfacedby.com/api/v1/mcp/public/"
    }
  }
}
```

### Other clients

Any client that supports remote Streamable HTTP servers can connect with the URL above. For a client that only speaks stdio, use a bridge such as `mcp-remote`:

```json
{
  "mcpServers": {
    "surfacedby-ai-visibility": {
      "command": "npx",
      "args": ["mcp-remote", "https://api.surfacedby.com/api/v1/mcp/public/"]
    }
  }
}
```

### ChatGPT

A ChatGPT app built on this server is in review for the ChatGPT app directory. Status: [https://surfacedby.com/tools/free-ai-visibility-mcp/chatgpt](https://surfacedby.com/tools/free-ai-visibility-mcp/chatgpt).

## Try it

```
Audit the AI visibility of yourbrand.com. We sell to small accounting firms in the UK.
```

```
Can ChatGPT and Perplexity crawl yourbrand.com? If not, what exactly should we change?
```

```
I run yourbrand.com. When people ask AI for the best tool in our category,
what could stop it from recommending us, and what should we fix first?
```

```
Here is what ChatGPT said when I asked about my business: "<paste the answer>".
My site is https://yourbrand.com. Does it actually cite us, or only name us?
Is anything in it wrong compared with our own pages?
```

```
Compare the pricing and feature pages of competitor-a.com and competitor-b.com
for a small business choosing between them. Use only what their pages say,
and list what is unknown.
```

```
Check https://yourbrand.com/pricing. Which facts on it can an AI system read,
and what is missing or unclear?
```

## Tools

All tools are read-only, free, and need no account. Each one is also a plain HTTP route.

### `surfacedby_plan_ai_visibility_audit`

**Plan an AI visibility audit.** The step-by-step checklist for an AI visibility audit of a business website: each step, the tools to use, what a good result looks like, the rules to follow, the SurfacedBy research that applies to the goal, and how many requests remain. Makes no request to the website.

| Input | Type | Notes |
|---|---|---|
| `business_url` | string | The business website. Bare domains are accepted. |
| `goal` | string, optional | The audit goal; a full audit when omitted. One of: `full_audit`, `compare_competitors`, `check_answers`, `fix_crawler_access`. |
| `market` | string, optional | Country, region or city the business serves. |
| `language` | string, optional | Language of the business and its buyers. |
| `competitors` | array of strings, optional | Up to 5 competitors the user already knows. |

REST: `GET https://api.surfacedby.com/api/v1/public/audit/plan`

### `surfacedby_inspect_page_evidence`

**Inspect website facts and buyer information.** Read up to five public pages, without running JavaScript, and return their sections, tables, links and structured data, each with its source, to check buyer information, compare offers and confirm claims. Also lists technical notes, structured data that repeats across pages, and how many requests remain. Technical notes are observations, not automatically problems for the business. Pages that could only be read in part, or not at all, are marked. Runs no AI queries and does not check AI visibility.

| Input | Type | Notes |
|---|---|---|
| `urls` | array of strings | 1 to 5 public HTTP(S) URLs. Bare domains are accepted. |

REST: `GET https://api.surfacedby.com/api/v1/public/audit/page-evidence`

### `surfacedby_check_ai_crawler_access`

**Check AI crawler access.** Check which AI crawlers a site allows, limits or blocks in robots.txt, what that means for each AI platform and the search index it uses, where to submit pages, whether a security check blocks an ordinary visit, homepage noindex, llms.txt and Content-Signal, with fixes ready to copy. Reads the site's public files and makes one ordinary page request, so firewall rules aimed at crawlers' own IP addresses do not show up here.

| Input | Type | Notes |
|---|---|---|
| `domain` | string | A domain or any URL on the site. |

REST: `GET https://api.surfacedby.com/api/v1/public/audit/ai-crawler-access`

### `surfacedby_analyze_answer_evidence`

**Check whether an AI answer cites or names you.** Check an AI answer the user pastes in: which businesses it names and which sources it links. Sorts the linked sources by type and follows Google and Gemini redirect links where supported, within the request limit. The result describes this one answer only, not whether it is accurate or how visible a business is in general, and copying an answer can drop its links. Factual verification requires separate source evidence; this tool analyzes the supplied answer. Runs no AI queries and cannot tell why a model included or left out a business.

| Input | Type | Notes |
|---|---|---|
| `answer` | string | The AI answer text. Markdown links are read. The whole request is limited to 64 KB, about 60,000 characters of plain text. |
| `brand_name` | string, optional | Helps detect mentions where the name differs from the domain. |
| `business_url` | string | The business website to look for. Bare domains are accepted. |
| `competitor_domains` | array of strings, optional | Up to 10 competitor domains, so their pages are labelled as competitors. |
| `language` | string, optional | Language of the answer. |
| `platform` | string, optional | The AI platform that wrote the answer. One of: `chatgpt`, `perplexity`, `gemini`, `claude`, `ai_mode`, `grok`, `deepseek`, `other`. |

REST: `POST https://api.surfacedby.com/api/v1/public/audit/answer-check`

### `surfacedby_get_ai_source_landscape`

**See where AI platforms get their answers.** For each AI platform, the mix of source types it cites, recent changes in which sources it cites, and how its answers cite, from SurfacedBy's published AI Search Index, with the data date, the public page and related research with links. Figures are pooled across many brands: they describe each platform, not any one business.

| Input | Type | Notes |
|---|---|---|
| `platform` | string, optional | Limit the result to one AI platform. One of: `chatgpt`, `perplexity`, `gemini`, `claude`, `ai_mode`, `grok`, `deepseek`. |
| `topic` | string, optional | Select research findings on one topic. One of: `crawlers`, `robots`, `firewall`, `cloudflare`, `retrieval`, `training`, `indexes`, `competitors`, `sources`, `reddit`, `youtube`, `schema`, `llms_txt`, `variance`, `measurement`, `chatgpt`, `perplexity`, `gemini`, `claude`, `ai_mode`, `grok`. |

REST: `GET https://api.surfacedby.com/api/v1/public/audit/ai-source-landscape`

## Prompts and resources

Clients that show MCP prompts get four ready-made commands: **Full AI visibility audit**, **Compare me with competitors**, **Check how AI answers describe us** and **Fix my AI crawler access**. Each takes the business URL and optional competitors and market.

Two resources are available to clients that read them: `surfacedby://method/ai-visibility-audit` (the full audit method) and `surfacedby://research/findings` (the published research findings, each with its sample, date and link).

## Plain HTTP

Every tool is also a route on `https://api.surfacedby.com`, for apps and catalogs that call web APIs instead of MCP. No key, no account. GET routes take the inputs above as query parameters; repeat a parameter to pass a list, for example `?urls=https://example.com/&urls=https://example.com/pricing`. The answer check takes a JSON body because answers can be long.

| Route | Same as |
|---|---|
| `GET /api/v1/public/audit/ai-crawler-access` | `surfacedby_check_ai_crawler_access` |
| `GET /api/v1/public/audit/ai-source-landscape` | `surfacedby_get_ai_source_landscape` |
| `POST /api/v1/public/audit/answer-check` | `surfacedby_analyze_answer_evidence` |
| `GET /api/v1/public/audit/page-evidence` | `surfacedby_inspect_page_evidence` |
| `GET /api/v1/public/audit/plan` | `surfacedby_plan_ai_visibility_audit` |

Results are the same JSON the tools return. A page we could not read comes back in the result with the reason, such as a robots.txt rule, not as an error. Errors are JSON too, such as `{"error": "invalid_public_url", "retryable": false}`: `422` for an input we cannot use, `429` with `Retry-After` when the shared daily allowance is used up or one address calls too often, `503` when the service is briefly unavailable. The full description is in [openapi.json](openapi.json).

## Track it over time

This server works on the pages and answers in your conversation, and its source data is pooled across many brands. To track how ChatGPT, Perplexity, Gemini and other AI platforms mention your brand over time, which competitors they recommend instead, and which sources they trust, use [SurfacedBy](https://surfacedby.com). Or run a one-off check with the [free AI visibility checker](https://surfacedby.com/tools/ai-visibility-checker).

Pages that need JavaScript, a login or a bot challenge to load are reported as unavailable, never guessed.

## Limits and fair use

- Up to 5 URLs per inspection call. Request use depends on the pages, redirects and crawler checks needed; cached page snapshots reduce repeat fetching.
- The server is shared and free, with daily and monthly request budgets and a daily cap per destination website. When a budget is used up, the tools return a clear error until it resets. The plain HTTP routes also limit how often one address can call them.
- Fetches use the user agent `Mozilla/5.0 (compatible; SurfacedBy/1.0; +https://surfacedby.com/bot)`, obey robots.txt rules for `User-agent: SurfacedBy`, and follow only validated public redirects.

## Privacy

Page snapshots are cached for up to 24 hours so repeat checks are fast, then deleted. Answers you submit are analyzed in the request and not stored. Usage is recorded as daily totals, plus a hashed per-site count that resets every day to stop one website being hit too often. No prompts, answers or user identifiers are kept. Calls are never linked to SurfacedBy accounts or website visitors.

Privacy policy: [https://surfacedby.com/privacy](https://surfacedby.com/privacy). Terms: [https://surfacedby.com/terms](https://surfacedby.com/terms).

## Support

Open an issue in this repository or contact us at [https://surfacedby.com/contact](https://surfacedby.com/contact).

## About

Built by [Ali Khallad](https://github.com/bomsn) at [SurfacedBy](https://surfacedby.com), which tracks how AI platforms mention, cite and recommend brands.

This repository holds the documentation, plugin files and registry metadata for the hosted server, at [https://github.com/surfacedby/ai-visibility-mcp](https://github.com/surfacedby/ai-visibility-mcp). The server itself runs as part of the SurfacedBy platform.

## License

MIT for the contents of this repository.
