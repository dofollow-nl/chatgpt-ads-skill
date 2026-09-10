# OpenAI Advertiser API reference (condensed from the OpenAPI spec, v2.3.0)

Base URL `https://api.ads.openai.com/v1`. Header `Authorization: Bearer
$OPENAI_ADS_API_KEY`. JSON in, JSON out, except uploads (multipart).
Full spec: https://developers.openai.com/ads/openapi.json. Markdown docs:
append `.md` to any page under https://developers.openai.com/ads/.

## Contents

1. Common conventions
2. Ad account
3. Campaigns
4. Ad groups
5. Ads
6. Uploads
7. Geo lookup
8. Custom audiences
9. Conversions
10. Insights (summary, details in insights.md)
11. Product feeds
12. Bulk mutation jobs
13. Serving issue codes
14. Review reason codes

## 1. Common conventions

- IDs: `cmpn_`, `adgrp_`, `ad_`, `file_`, `caud_`, `clidsrc_`, `ces_`, `feed_`.
- Lists: `GET` with `limit` (1–500, default 20), `after` / `before` cursors
  (use the previous page's `last_id` / `first_id`), `order` asc|desc,
  optional `name` filter and `include=serving_issues`. Response:
  `{object:"list", data:[...], first_id, last_id, has_more}`.
- Status flow per object: `paused` <-> `active` -> `archived` (final).
  Dedicated actions: `POST .../activate`, `.../pause`, `.../archive`.
  Updating with `status` in the body also works.
- Creates accept an `Idempotency-Key` header. Same key + same body returns
  the existing object.
- Money in requests: integer micros (1,000,000 = one unit of account
  currency). Money in insights: plain decimals.
- Timestamps: Unix seconds. `start_time` / `end_time` on campaigns must be
  between 946684800 and 4102444800.
- Names: 3–1000 chars, at least one non-space character.
- Rate limits: 600 req/min per endpoint, 1,200 req/min overall, checked per
  ad account and per IP.

## 2. Ad account

| Method | Path | Notes |
| --- | --- | --- |
| GET | `/ad_account` | `id, name, url, preview_url, status, timezone, currency_code, review{status, reason, screenshot_url}, account_integrity_review` |
| POST | `/ad_account/brand` | body `{name?, url? (1–2048), favicon_file_id?}`; favicon comes from `POST /upload` with `purpose=account_favicon` |
| POST | `/ad_account/activate`, `/ad_account/pause` | account-level kill switch |
| GET/POST | `/ad_account/spend_limit_windows` | date range limits `{start_date, end_date (YYYY-MM-DD, end exclusive), amount_micros, name?, io_id?}`; edit at `/{window_id}`, delete at `/{window_id}/delete`. GET also returns `daily_limit`, `revision`, `earliest_daily_start_date`, `can_create_daily_limit`. Postpaid invoice accounts only; needs billing permission |
| POST | `/ad_account/daily_spend_limit` | since 2026-09-09: daily allowance shared across campaigns, renews at midnight account time. `{amount_micros, expected_revision (revision from the GET above), start_date? (never today; defaults to earliest_daily_start_date), end_date? (exclusive, null = open)}`. Same endpoint edits an existing limit (omit start_date). Cannot overlap date range limits; a decrease below recorded spend is rejected |
| POST | `/ad_account/daily_spend_limit/delete` | `{expected_revision}`; response `spend_limits.daily_limit: null` |
| GET | `/ad_accounts` | only for partner/OAuth keys that span accounts |
| GET | `/me` | opaque identifier of the authenticated user |
| POST | `/api_keys` | create another key scoped to the same account |

## 3. Campaigns

`GET /campaigns`, `POST /campaigns`, `GET /campaigns/{id}`,
`POST /campaigns/{id}`, `POST /campaigns/{id}/activate|pause|archive`.

Create body:

| Field | Required | Type / values |
| --- | --- | --- |
| `name` | yes | string 3–1000 |
| `status` | yes | `active` \| `paused` |
| `budget` | yes | `{lifetime_spend_limit_micros?: int ≥1000000, daily_spend_limit_micros?: int ≥1000000}` |
| `description` | no | string |
| `start_time`, `end_time` | no | unix seconds; omit start for immediate |
| `bidding_type` | no | `impressions` (default) \| `clicks` \| `conversions`; immutable after create |
| `objective` | no | `reach` \| `clicks` \| `conversions` |
| `billing_event_type` | no | `impression` \| `click` |
| `mode` | no | `product_feed` \| `business_agent` |
| `product_feed_id` | with product_feed mode | string |
| `business_agent_id` | with business_agent mode | string |
| `conversion_event_setting_ids` | for conversions bidding | exactly one id; immutable |
| `targeting` | no | see below |
| `landing_page_configuration` | no | `{query_string_template}` appended to landing URLs |

Targeting object:

```json
{
  "locations": { "countries": ["NL"], "include": [{ "id": "2000043" }] },
  "excluded_locations": { "countries": [], "include": [] },
  "custom_audiences": { "ids": ["caud_1"] },
  "excluded_custom_audiences": { "ids": ["caud_2"] },
  "platforms": { "included": ["web", "ios_app", "android_app"] }
}
```

`locations.include` takes up to 2,500 location ids from geo lookup. Omit
`targeting` (or set it to null on update) for all available locations. The
older guide says location exclusions are unsupported; the spec now has
`excluded_locations`, so try it and fall back to inclusion-only if the API
rejects it.

Update body: `name, description (nullable), start_time, end_time (nullable),
status (active|paused|archived), budget, targeting (nullable),
landing_page_configuration, conversion_event_setting_ids`. `409
custom_audience_mutation_conflict` means an audience is mid-mutation; wait
and retry.

Campaign object adds `created_at, updated_at, product_feed_id,
serving_issues[]` (when `include=serving_issues`).

## 4. Ad groups

`GET /ad_groups?campaign_id=`, `POST /ad_groups`, `GET /ad_groups/{id}`,
`POST /ad_groups/{id}`, `POST /ad_groups/{id}/activate|pause|archive`.

Create body:

| Field | Required | Type / values |
| --- | --- | --- |
| `campaign_id` | yes | string |
| `name` | yes | 3–1000 |
| `status` | yes | `active` \| `paused` |
| `description` | no | string |
| `context_hints` | no | string[] up to 2,000 entries |
| `bidding_config.billing_event_type` | yes | `impression` \| `click` |
| `bidding_config.strategy` | no | `fixed_bid` \| `maximize_clicks` \| `maximize_conversions` |
| `bidding_config.max_bid_micros` | no | int ≥1; omit together with strategy to get AutoBid |
| `bidding_config.custom_audience_bid_multipliers[]` | no | `{custom_audience_id, bid_multiplier_micros 100000–10000000}` (0.1x–10x) |
| `product_set` | product-feed campaigns | `{product_feed_id, filters?[]}`; inherits the campaign feed if omitted |
| `landing_page_configuration` | no | `{query_string_template}` |

Product set filter: `{field, operator, values: string[]}`. Fields: title,
body, item_id, offer_id, price, target_url, image_url, product_category,
brand, seller_name, external_seller_id, star_rating, condition, age_group.
Operators: `in, not_in, gt, gte, lt, lte, contains, not_contains,
starts_with` (gt/gte/lt/lte only for price and star_rating). Numbers as
strings. No duplicate fields in one set.

Update: all optional; send the full `bidding_config` and full `product_set`
when changing either. `description: null` clears it.

## 5. Ads

`GET /ads?ad_group_id=`, `POST /ads`, `GET /ads/{id}`, `POST /ads/{id}`,
`POST /ads/{id}/preview`, `POST /ads/{id}/activate|pause|archive`.

Create body:

| Field | Required | Type / values |
| --- | --- | --- |
| `ad_group_id` | yes | string |
| `name` | yes | 3–1000 |
| `status` | yes | `active` \| `paused` |
| `creative.type` | yes | `chat_card` \| `product_ad_template` |
| `creative.title` | yes | 3–50 chars |
| `creative.body` | yes | ≤100 chars (may be empty string) |
| `creative.target_url` | chat_card | ≤2048 chars |
| `creative.file_id` | chat_card | from `/upload` |
| `creative.price` | no | ≤100 chars, text or `{{product.price}}` |
| `creative.image_crop` | no | `{x, y, width, height}` fractions 0–1, square crop; chat_card only |
| `landing_page_configuration` | no | `{query_string_template}` |

Template tokens for `product_ad_template`: `{{product.title}}`,
`{{product.body}}`, `{{product.price}}`, `{{product.brand}}`.

Ad object adds `review_status` (`in_review` \| `approved` \| `rejected`),
`review{status, reason, screenshot_url}`, `appeal`, `creative.image_url`,
`serving_issues[]`.

Preview: `POST /ads/{id}/preview` returns `{body}` with iframe HTML, valid
24 hours.

## 6. Uploads

| Endpoint | Body | Returns |
| --- | --- | --- |
| `POST /upload` | JSON `{image_url}` or multipart `file=@x.png`; optional `purpose=account_favicon` | `{file_id}` |
| `POST /uploads` | multipart `file=@audience.csv;type=text/csv`, `purpose=custom_audience` | `{file_id}` |

Image spec is not published in the spec. Square 1024x1024 PNG under 1 MB
is known to pass. Use `image_crop` on the ad if the source is not square.

## 7. Geo lookup

`GET /geo_lookup/search?q=...&limit=5` returns `{count, query, results:[{id,
name, canonical_name, country_code, type (country|region|dma), region_code,
parent_id, parent_country}]}`. A CSV of all targets lives at
https://developers.openai.com/ads/openai-geotargets.csv.

## 8. Custom audiences

Feature-gated per account (403 if off). Files: UTF-8 CSV or TXT, one
identifier type per file, ≤500 MB, ≤5,000,000 rows. Identifier types:
`email`, `phone` (E.164), `email_sha256`, `phone_number_sha256`. Header
optional in CSV (`email`, `phone_number`, `email_sha256`,
`phone_number_sha256`). Roughly 25,000 matched users needed; `status:
ready` is the only reliable signal. Processing 20–30 minutes.

| Method | Path | Body |
| --- | --- | --- |
| GET | `/custom_audiences?limit&intended_use=targeting\|bid_multiplier` | |
| POST | `/custom_audiences` | `{name, description?, file_id, identifier_type?, filename, mimetype, file_size}` |
| GET | `/custom_audiences/{id}` | status, `membership_revision`, count ranges (`under_25k`, `25k_100k`, ...) |
| POST | `/custom_audiences/{id}/add` \| `/remove` | `{file_id}` or `{identifiers:[{identifier_type, identifier}]}`, optional `expected_revision`; `Idempotency-Key` header required |
| POST | `/custom_audiences/{id}/replace` | `{file_id, expected_revision}` |
| POST | `/custom_audiences/merge` | `{name, custom_audience_ids: 2–64 ids}` |
| GET | `/custom_audiences/{id}/operations/{op_id}` | `{operation_id, custom_audience_id, operation, status}` |
| POST | `/custom_audiences/{id}/archive` | permanent |

Statuses: upload_pending, processing, rockset_ingest_pending, publishing,
ready, too_small, failed, archived.

## 9. Conversions

| Method | Path | Body / notes |
| --- | --- | --- |
| POST | `/conversions/pixels` | `{name, client_type:"web"}` → `{id: clidsrc_, pixel_id, name, client_type}` |
| GET | `/conversions/pixels` | list |
| POST | `/conversions/api_keys` | `{name}` → `{name, api_key}` (server-side key, shown once) |
| POST | `/conversions/event_settings` | `{name, event_type, custom_event_name?, attribution_window_days: 30, source_ids:[one clidsrc id]}` |
| GET | `/conversions/event_settings` | includes `campaigns[]`, `archived`, `version` |
| GET | `/conversions/events` | recent sampled events, for debugging the pixel |
| POST | `/conversions/insights` | `{aggregation_level, time_granularity: none\|daily, breakdown?: device\|country, time_ranges:[...], entity_ids?, group_by_entity?, include_zero_rows?}` → rows `{entity_id, date?, device?, country?, conversions, click_through_conversions, view_through_conversions}` |

Standard event names: appointment_scheduled, checkout_started,
contents_viewed, items_added, lead_created, order_created, page_viewed,
registration_completed, subscription_created, trial_started, plus
`custom` with `custom_event_name` (1–64 chars, lowercase letters, digits,
underscore, dash). Custom events cannot be an oCPC optimization goal.

Browser pixel: script `https://bzrcdn.openai.com/sdk/oaiq.min.js`,
`oaiq("init", {pixelId})`, `oaiq("measure", "lead_created", {type:
"customer_action"})`. Server side: `POST
https://bzr.openai.com/v1/events?pid=<PIXEL-ID>` with the Conversions API
key as bearer, batches ≤1,000 events, `timestamp_ms` within 7 days, shared
`id` per event for browser/server dedup. Amounts in minor units (cents).

## 10. Insights

`GET /ad_account/insights`, `/campaigns/{id}/insights`,
`/ad_groups/{id}/insights`, `/ads/{id}/insights`. Query params
`time_granularity` (hourly|daily|monthly|none), `aggregation_level`
(ad_account|campaign|ad_group|ad), `time_ranges[]` (JSON:
`{"type":"date_range","since":"2026-09-01","until":"2026-09-07"}`),
`fields[]`, `filters[]`, `sort[]`, `segments[]` (product|country|device),
`includes[]`, `limit` 1–2000, `after`/`before`. Metrics: impressions,
clicks, spend, ctr, cpc, cpm. See insights.md for field grammar.

## 11. Product feeds

| Method | Path | Notes |
| --- | --- | --- |
| POST | `/feeds` | `{name ≤255, countries?[]}`; the hosted URL / SFTP connection is configured in Ads Manager |
| GET | `/feeds` | `{name, feed_id, countries, currencies, product_count, campaign_count, hosted_url_configured, sftp_configured}` |
| GET | `/feeds/uploads` | recent imports with diagnostics |
| POST | `/feeds/{id}/products/query` | `{filters?[], limit ≤500, after?}` to test product-set filters |
| PATCH | `/feeds/{id}/products` | delta updates of price/availability/title |
| GET/POST | `/feeds/{id}/sftp_access` (+ `/activate`, `/pause`) | SFTP credentials |
| POST | `/feeds/{id}/archive` | permanent |

Feed rows must set `is_ads_eligible` to true to be used by Ads.

## 12. Bulk mutation jobs

`POST /bulk_mutation_jobs` with `{validate_only?, partial_failure?
(default true), operations:[{operation_id, type, idempotency_key (creates)
| target_resource_id (updates), input}]}`. Types: `campaign.create|update`,
`ad_group.create|update`, `ad.create|update`. Up to 1,000 operations, 16 MiB
body, 512 KiB per operation, 10 job creates per 10 s. Poll `GET
/bulk_mutation_jobs/{id}` until `completed`, `partially_failed` or
`failed`; per-operation results at `/bulk_mutation_jobs/{id}/operations`.
Use `raw` in the CLI for these.

## 13. Serving issue codes

Returned in `serving_issues[]` when `include=serving_issues`.

Account level: ad_account_suspended,
ad_account_brand_review_missing_favicon,
ad_account_brand_review_escalated_review, ad_account_brand_review_rejected,
ad_account_brand_review_in_progress,
ad_account_payment_method_missing_or_unauthorized,
ad_account_threshold_payment_failed,
ad_account_persona_verification_not_approved,
ad_account_persona_verification_step_up_required,
ad_account_budget_exhausted.

Campaign / ad group: campaign_not_active, campaign_not_started,
campaign_ended, campaign_has_no_ad_groups,
campaign_has_no_serving_ready_ad_groups, campaign_budget_exhausted,
ad_group_not_active, ad_group_has_no_ads, ad_group_has_no_serving_ready_ads,
partial_serving_* (some children fine, some not).

Ad: ad_not_active, review_not_approved, ad_in_review,
landing_page_crawl_issue, ad_over_18_only, policy_country_targeting_blocked,
policy_country_targeting_limited, title_missing, advertiser_name_missing,
image_or_favicon_missing, target_url_invalid,
reserved_query_params_present, product_feed_id_missing.

## 14. Review reason codes

`review.reason` on ads and on the account: crawl_failed,
crawler_bot_blocked, crawler_captcha, crawler_login_required, crawler_400,
crawler_401, crawler_403, crawler_404, crawler_408, crawler_410,
crawler_429, crawler_500, crawler_502, crawler_503, crawler_504,
robots_txt, unsupported_content_type,
landing_page_image_processing_failed, landing_page_unusable,
missing_favicon. Almost all are fixed on the client's website (allow the
OpenAI crawler, remove login walls, serve a favicon), not in the API.
