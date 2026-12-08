# chatgpt-ads skill

An [agent skill](https://skills.sh) for planning, launching, troubleshooting and reporting on **ChatGPT Ads** (OpenAI Ads: sponsored chat cards inside ChatGPT) straight against the [OpenAI Advertiser API](https://developers.openai.com/ads/api-overview). No third-party MCP or SaaS in between.

Built by [dofollow](https://dofollow.nl), an online marketing agency in Arnhem, the Netherlands, that focuses on clear, measurable marketing: effective campaigns, smart strategies and lasting optimisation.

## What it covers

- Per-ad-account API keys (one key per account, as OpenAI issues them)
- Campaigns, ad groups with **context hints**, `chat_card` and `product_ad_template` creatives
- Geo targeting (country, region, DMA), custom audiences, bid multipliers
- Conversion tracking: pixel, Conversions API, event settings, conversion-optimized (oCPC) campaigns
- Review status and serving-issue diagnosis (why is my ad not serving)
- Insights reporting with segments, filters and conversions
- Product feeds for catalog campaigns

Everything is created `paused` by default and activated only after explicit approval. Money is entered in account currency and converted to the integer micros the API expects.

House conventions baked in: two ads per ad group (A and B, different copy) as a permanent A/B test, and UTM tagging on every ad via the landing page query string (`utm_source=chatgpt`, `utm_medium=cpc`, `utm_campaign`, `utm_term` = ad group, `utm_content` = A or B, underscores instead of spaces), never in `target_url`. Change the convention in `references/campaign-creation.md` if yours differs.

## Install

```bash
npx skills add dofollow-nl/chatgpt-ads-skill
```

Or copy this directory to `~/.claude/skills/chatgpt-ads/`.

## Setup

1. Create an API key in [Ads Manager](https://ads.openai.com) under Settings > API keys. Each key is scoped to one ad account.
2. Store it either as the environment variable `OPENAI_ADS_API_KEY`, or per account in `~/.config/openai-ads/keys.json`:

```json
{ "clientname": "oaads_..." }
```

3. Verify:

```bash
python3 scripts/oai_ads.py --account clientname account
```

## Layout

| Path | Purpose |
| --- | --- |
| `SKILL.md` | Workflow, rules that cost money when missed, routing to references |
| `references/api-reference.md` | Endpoints, fields, enums, limits, serving-issue and review-reason codes (condensed from the OpenAPI spec) |
| `references/campaign-creation.md` | Chat card and product-feed flows, geo, brand review and favicon, activation, rejections |
| `references/creative-and-context-hints.md` | How to write context hints, titles, bodies, images, landing pages, bidding starting points |
| `references/audiences-and-conversions.md` | Custom audiences, pixel and Conversions API setup, oCPC |
| `references/insights.md` | Reporting query grammar and a report template |
| `references/field-learnings-doublesmart.md` | Field results from 22 advertisers (Doublesmart webinar): fit check, clicks versus conversions bidding, buyer-style hints, landing pages, titles, measuring the right phase |
| `scripts/oai_ads.py` | Standard-library Python CLI wrapping the API, with `--dry-run` |
| `evals/evals.json` | Test prompts with expectations for the skill-creator eval loop |

## CLI quick look

```bash
oai_ads.py --account x tree --issues
oai_ads.py --account x campaigns create --name "Pilot NL" --lifetime 300 --bidding clicks --countries NL
oai_ads.py --account x adgroups create --campaign cmpn_... --name "Topic" --billing click --max-bid 0.60 --hints-file hints.txt
oai_ads.py --account x upload --file card.png
oai_ads.py --account x ads create --adgroup adgrp_... --name "A - ..." --title "..." --body "..." --url "https://..." --file-id file_... \
  --utm "$(oai_ads.py utm --campaign "Pilot NL" --adgroup "Topic" --variant A)"
oai_ads.py --account x insights --level campaign --since 2026-09-01 --until 2026-09-07 --table
```

Add `--dry-run` to any command to print the HTTP request instead of sending it.

## Status

The API surface is taken from the official OpenAPI spec (v2.3.0) and docs as of September 2026. The CLI has been exercised against a mock server and in dry-run mode; report anything the live API rejects as an issue. The chat-card image spec (square 1024x1024 PNG under 1 MB) is not in the official spec and is marked as a safe choice rather than a hard rule.

## License

MIT, see [LICENSE](LICENSE).
