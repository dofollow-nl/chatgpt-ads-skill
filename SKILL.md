---
name: chatgpt-ads
description: >
  Plan, launch, troubleshoot and report on ChatGPT Ads, also called OpenAI Ads
  (sponsored chat cards inside ChatGPT), directly against the OpenAI Advertiser API
  (api.ads.openai.com) using the bundled CLI, with no third-party MCP or SaaS
  in between. Covers per-account API keys, campaigns, ad groups with context
  hints, chat_card and product-feed creatives, geo targeting, custom
  audiences, pixel and Conversions API setup, conversion-optimized (oCPC)
  campaigns, review and serving-issue diagnosis, and insights reporting. Use
  this skill whenever the user mentions OpenAI Ads, ChatGPT ads, ChatGPT
  advertenties, "adverteren in ChatGPT", chat card ads, Ads Manager at
  ads.openai.com, context hints, or wants to build, audit, fix or report on any
  campaign that runs inside ChatGPT, even when they just say "OpenAI campagne
  voor [klant]" or "zet dit in ChatGPT". Not for Google, Meta or Microsoft ads,
  and not for generating the Shopify product feed itself.
---

# ChatGPT Ads (OpenAI Ads)

ChatGPT Ads (OpenAI calls them OpenAI Ads) are sponsored `chat_card` units shown below a ChatGPT answer,
labelled Sponsored and separate from the model's reply. There are no
keywords. An ad group carries `context_hints`: plain-language descriptions of
the conversations the ad belongs in. OpenAI matches the live chat context
against the hints, the creative text and the landing page in a
relevance-weighted auction. That makes the hints and the landing page as
important as the bid. Product-feed campaigns (catalog ads) and
conversion-optimized bidding exist as well.

Everything below talks to `https://api.ads.openai.com/v1` with a bearer API
key. Two ways to do that:

- **A ChatGPT Ads MCP server**, if one is connected in the session (tools
  such as `accounts_list`, `account_tree`, `campaign_create`, `ad_create`,
  `insights_report`). Prefer it when present: keys stay on the server and
  amounts are entered in account currency. The workflow and rules below
  apply unchanged; the CLI commands map one-to-one onto tool names.
- **The bundled CLI** `scripts/oai_ads.py` for local work, dry-runs before a
  key exists, file uploads (audience CSVs, local images) and anything the
  MCP does not wrap. Python 3 standard library only.

## Setup: one key per ad account

An Ads API key is created in Ads Manager (ads.openai.com) under Settings and
is scoped to exactly one ad account. There is no "list all accounts" call for
a normal key, so an agency keeps one key per client.

Store keys in one of two places (the script checks both):

1. Environment variable `OPENAI_ADS_API_KEY` (single account, quick tests).
2. `~/.config/openai-ads/keys.json` with named accounts, selected with
   `--account`:

```json
{ "acme": "oaads_...", "otherclient": "oaads_..." }
```

Verify before doing anything else:

```bash
python3 ~/.claude/skills/chatgpt-ads/scripts/oai_ads.py --account acme account
```

A 401 means the key is missing, wrong or revoked. A 403 on a specific feature
(custom audiences, conversion bidding) means that feature is not enabled for
the account and only an OpenAI representative can switch it on.

## Rules that matter, and why

- **All money going in is integer micros** in the account currency.
  €1.00 = `1000000`. The script accepts plain amounts with `--lifetime 300`
  and converts, but raw JSON must already be micros. Insights come back as
  plain floats, not micros. Mixing these up is the most common way to
  create a €300,000 campaign by accident.
- **Create everything `paused`, activate after the user has seen the
  tree.** Ads enter `review_status: in_review` on creation and only serve
  after `approved`. Campaign, ad group and ad must all be `active` for
  anything to run, so activating in the wrong order costs nothing but
  activating a wrong creative costs money.
- **Archive is irreversible** at every level (campaign, ad group, ad,
  audience). Pause instead unless the user explicitly wants it gone.
- **Creates carry an `Idempotency-Key`.** The script derives one from the
  request body, so re-running a failed command returns the existing object
  instead of a duplicate. Pass `--idempotency-key` to override.
- **Conversion-optimized campaigns are locked at creation.** `bidding_type`
  and `conversion_event_setting_ids` cannot be changed afterwards, so
  confirm the goal event before creating.
- **Titles max 50 chars (min 3), body max 100 chars.** Longer copy is a
  400. Write copy to fit before calling the API.
- **A `chat_card` needs `target_url` and `file_id`.** Upload the image
  first (`upload --url` or `upload --file`), then pass the returned id.
  `product_ad_template` creatives get image and URL from the feed item and
  need neither.
- **Rate limits:** 600 requests per minute per endpoint, 1,200 overall.
  Only relevant if you loop over big accounts; the script does not retry.

## Workflow

### 1. Discover

Run these first so the plan is grounded in what the account already has:

```bash
oai_ads.py --account X account            # currency, timezone, brand review status
oai_ads.py --account X tree --issues      # campaigns > ad groups > ads, with review + serving issues
oai_ads.py --account X conversions events # existing conversion event settings
oai_ads.py --account X audiences list     # custom audiences and their readiness
```

`account` shows `review.status` for the brand. If it is not `approved`, or
`serving_issues` mention `ad_account_brand_review_missing_favicon`, nothing
will serve regardless of campaign setup. See references/campaign-creation.md
for the favicon fix.

### 2. Plan and confirm

Before creating anything, settle these with the user. Do not invent budgets,
countries or copy:

- Objective: reach, clicks or conversions. Conversions requires an existing
  standard event setting (not `custom`) and the feature enabled on the account.
- Budget: lifetime and/or daily, in account currency. Both fields exist;
  most accounts use lifetime.
- Geo: country codes (`NL`, `BE`) or region/DMA ids from `geo <query>`.
  Omitting targeting means all available locations.
- Ad group context hints: 8 to 25 concrete phrases describing conversations,
  not keywords. See references/creative-and-context-hints.md.
- Creative: title (≤50), body (≤100), a clean landing URL (no UTMs, see
  below), square image (1024x1024 PNG or JPEG is the safe choice).
- Ads: always two per ad group, variant A and variant B, with different
  copy (a different angle, not a word swap) and the same landing page.
  That is the A/B test; `utm_content` tells them apart in GA4.
- UTM tagging (house convention, always): set it in the landing page
  query parameters (`landing_page_configuration.query_string_template`)
  on every ad, never inside `target_url` and not on the ad group. Values:
  `utm_source=chatgpt&utm_medium=cpc&utm_campaign=<campaign name>&utm_term=<ad group name>&utm_content=<A|B>`,
  spaces replaced by underscores (never `%20`). `oai_ads.py utm` builds
  the string. See references/campaign-creation.md.
- Bidding: `billing_event_type` impression or click. `--max-bid` alone is
  a fixed bid (`strategy` may be omitted); omit both `--max-bid` and
  `--strategy` for AutoBid; `--strategy maximize_clicks` or
  `maximize_conversions` are the automated alternatives.
- Optional: custom audiences to include or exclude, conversion event
  setting to attach.

Write the plan back as a short tree (campaign > ad group > ads with the
exact values) and get a yes.

### 3. Build, paused

```bash
oai_ads.py --account X campaigns create --name "Acme HR incompany" --status paused \
  --lifetime 300 --bidding clicks --countries NL
oai_ads.py --account X adgroups create --campaign cmpn_... --name "Werkdruk en verzuim" \
  --status paused --billing click --max-bid 0.60 \
  --hint "user asks how to reduce work pressure in their team" \
  --hint "manager preparing a difficult conversation about absenteeism"
oai_ads.py --account X upload --file ./card.png
# utm needs no key: utm_source=chatgpt&utm_medium=cpc&utm_campaign=Acme_HR_incompany&utm_term=Werkdruk_en_verzuim&utm_content=A
oai_ads.py --account X ads create --adgroup adgrp_... --name "A - Grip op werkdruk" --status paused \
  --title "Grip op werkdruk in je team" \
  --body "Incompany training voor leidinggevenden. Praktisch, direct toepasbaar." \
  --url "https://acme-hr.example/incompany/" --file-id file_... \
  --utm "$(oai_ads.py utm --campaign "Acme HR incompany" --adgroup "Werkdruk en verzuim" --variant A)"
oai_ads.py --account X ads create --adgroup adgrp_... --name "B - Verzuimgesprekken" --status paused \
  --title "Verzuimgesprekken die wél werken" \
  --body "Training op locatie voor teamleiders. Vraag een voorstel aan." \
  --url "https://acme-hr.example/incompany/" --file-id file_... \
  --utm "$(oai_ads.py utm --campaign "Acme HR incompany" --adgroup "Werkdruk en verzuim" --variant B)"
```

Every create prints the full object. Surface `id`, `status` and, for ads,
`review_status` to the user.

### 4. Preview and check

```bash
oai_ads.py --account X ads preview ad_...   # iframe preview, valid 24h
oai_ads.py --account X tree --issues        # review_status + serving_issues per level
```

`review.reason` explains a rejection. Most rejections are landing-page
crawl problems (`crawler_403`, `robots_txt`, `crawler_login_required`,
`missing_favicon`), which the user fixes on their site, then you create a
new ad or update the creative to trigger re-review.

### 5. Activate, only after explicit approval

```bash
oai_ads.py --account X ads activate ad_...
oai_ads.py --account X adgroups activate adgrp_...
oai_ads.py --account X campaigns activate cmpn_...
```

An `active` ad with `review_status: in_review` is not delivering yet; say
so rather than promising traffic.

### 6. Report

```bash
oai_ads.py --account X insights --level campaign --since 2026-09-01 --until 2026-09-07 --table
oai_ads.py --account X conversions insights --level campaign --since 2026-09-01 --until 2026-09-07
```

Insights give impressions, clicks, spend, ctr, cpc, cpm. Conversions are a
separate endpoint and split click-through from view-through. Same-day
attribution numbers are preliminary.

## CLI quick reference

| Task | Command |
| --- | --- |
| Account, brand review | `account`, `brand --name --url --favicon-file-id` |
| Whole account at a glance | `tree [--campaign ID] [--issues]` |
| Campaigns | `campaigns list\|get\|create\|update\|activate\|pause\|archive` |
| Ad groups | `adgroups list [--campaign ID]\|get\|create\|update\|activate\|pause\|archive` |
| Ads | `ads list [--adgroup ID]\|get\|create\|update\|activate\|pause\|archive\|preview` |
| Image upload | `upload --url URL` or `upload --file PATH [--purpose account_favicon]` |
| Geo lookup | `geo "Gelderland"` |
| UTM string for an ad | `utm --campaign NAME --adgroup NAME --variant A\|B` (no key needed) |
| Audiences | `audiences list\|get ID` |
| Conversions | `conversions pixels\|events\|create-pixel\|create-event\|insights` |
| Performance | `insights --scope ad_account\|campaign:ID\|adgroup:ID\|ad:ID --level ... --since --until` |
| Product feeds | `feeds list`, `feeds products FEED_ID [--filters JSON]` |
| Anything else | `raw METHOD /path [--json '{...}'] [--query k=v]` |
| Money helper | `micros 12.50` prints `12500000` |

Add `--dry-run` to any command to print the HTTP request without sending it;
it works without a key, so you can show the user exact calls before the
client has issued one. Multi-request commands (`tree`, `insights`,
`conversions events`) stop after the first request in dry-run because there
is no response to walk. `create` and `update` also accept `--json '{...}'`
or `--json-file` for fields the flags do not cover; JSON values win over
flags. `--utm "utm_source=chatgpt&utm_medium=cpc&..."` on campaign, ad group or ad
sets `landing_page_configuration.query_string_template`. House rule: the
full string on every ad, generated with `utm --campaign ... --adgroup ...
--variant A|B` (no key needed, underscores for spaces); keep `--url` free
of UTMs and leave the ad group template empty.

## Where to read next

| The user wants to... | Read |
| --- | --- |
| Launch a chat card or product-feed campaign, target regions, fix brand review or favicon, activate | references/campaign-creation.md |
| Write context hints, titles, bodies, choose images, pick a landing page | references/creative-and-context-hints.md |
| Upload or use custom audiences, set up pixel or Conversions API, create event settings, run conversion-optimized campaigns | references/audiences-and-conversions.md |
| Pull reports, segment by product/country/device, page through results | references/insights.md |
| Check exact field names, enums, limits, serving-issue and review-reason codes, bulk jobs | references/api-reference.md |
| Decide whether ChatGPT Ads fits a client, pick the conversion to optimise for, choose clicks versus conversions bidding, or back advice with field results (22 advertisers, Doublesmart webinar) | references/field-learnings-doublesmart.md |

## Safety

- Never activate an account, campaign, ad group or ad without the user's
  explicit go. Never archive on your own initiative.
- Never pass currency amounts into raw JSON; convert to micros first.
- Only upload first-party audience data the client has the right to use;
  the API terms forbid broker lists.
- Treat API keys and Conversions API keys as secrets: no logs, no chat
  echo, no source control.
- Report review and serving status truthfully. "Created and paused,
  awaiting review" is the honest state after a build.
