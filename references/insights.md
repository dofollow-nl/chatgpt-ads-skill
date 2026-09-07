# Insights and reporting

Four scopes, same response shape:

| Endpoint | Row entities allowed (`aggregation_level`) |
| --- | --- |
| `GET /ad_account/insights` | ad_account, campaign, ad_group, ad |
| `GET /campaigns/{id}/insights` | campaign, ad_group, ad |
| `GET /ad_groups/{id}/insights` | ad_group, ad |
| `GET /ads/{id}/insights` | ad |

## CLI

```bash
oai insights --level campaign --since 2026-09-01 --until 2026-09-07 --table
oai insights --scope campaign:cmpn_123 --level ad --granularity none --since 2026-09-01 --until 2026-09-07
oai insights --level campaign --granularity monthly --since 2026-06-01 --until 2026-09-07 \
  --fields campaign.name,campaign.impressions,campaign.clicks,campaign.spend,campaign.ctr,campaign.cpc
oai insights --level ad --segment country --since 2026-09-01 --until 2026-09-07
oai insights --level ad_account --segment product --include zero_impression_products --since ... --until ...
```

Defaults: scope `ad_account`, granularity `daily`, fields
`metadata.readable_time` (unless granularity none), `{level}.id`,
`{level}.name`, `{level}.impressions`, `{level}.clicks`, `{level}.spend`,
`{level}.ctr`, `{level}.cpc`. `--table` prints a Markdown table, otherwise
JSON rows. The script pages automatically up to `--max-rows` (default
2000).

## Parameter grammar (for `raw GET` or when the script does not cover it)

- `time_granularity`: hourly | daily | monthly | none (one bucket).
- `time_ranges[]`: one JSON object. `{"type":"date_range","since":"YYYY-MM-DD","until":"YYYY-MM-DD","timezone":"Europe/Amsterdam"}` (timezone optional, defaults to account timezone), or `hour_range` with `YYYY-MM-DDTHH`, or `unix_range` with `start`/`end` seconds. Bounds within 5 years, not in the future, full-hour aligned.
- `fields[]`: repeated. Metrics `{level}.impressions|clicks|spend|ctr|cpc|cpm`. Metadata: `campaign.name|description|status|start_time|end_time|budget.lifetime|budget.daily`, `ad_group.name|description|status`, `ad.title|copy|link|name|status|review_status`, `ad_account.name|url|budget.lifetime|budget.daily`, `metadata.readable_time|timezone`. Wire keys are flattened: `campaign.id` → `campaign_id`, `metadata.readable_time` → `readable_time`.
- `filters[]`: repeated JSON `{"field":"campaign.id","operator":"IN","value":["cmpn_1"]}`; operators IN, GREATER_THAN, LESS_THAN. ANDed.
- `sort[]`: JSON `{"field":"ad.clicks","direction":"desc"}`.
- `segments[]`: at most one of product | country | device. Segmented requests support none, daily, monthly only. Segment fields: `country.name`, `device.type`, `product.feed_id|item_id|title|price|availability|brand|...` and `{segment}.{metric}`.
- `override_segment_group_order[]`: list the segment and the aggregation level in the order you want grouping, e.g. product first then ad_account for product-first rows.
- `includes[]`: `zero_impression_items` (no segments) or `zero_impression_products` (segments=product, product first in group order).
- `limit` 1–2000 (default 20), `after` / `before` cursors from `last_id` / `first_id`.

Example raw call:

```bash
oai raw GET /ad_account/insights \
  --query time_granularity=none --query aggregation_level=ad \
  --query 'filters[]={"field":"campaign.id","operator":"IN","value":["cmpn_101"]}' \
  --query 'sort[]={"field":"ad.clicks","direction":"desc"}' --query limit=5 \
  --query 'fields[]=ad.id' --query 'fields[]=ad.name' --query 'fields[]=ad.clicks' --query 'fields[]=ad.spend' \
  --query 'time_ranges[]={"type":"date_range","since":"2026-09-01","until":"2026-09-07"}'
```

## Conversions

Separate endpoint, POST body:

```bash
oai conversions insights --level campaign --since 2026-09-01 --until 2026-09-07 [--ids cmpn_1,cmpn_2] [--daily] [--breakdown country|device]
```

Rows: `entity_id, date?, device?, country?, conversions,
click_through_conversions, view_through_conversions`. Join on entity id with
the insights rows to compute cost per conversion. Attribution window is the
one on the event setting (30 days by default). Current-day values shift as
conversions process.

## Reporting template

When the user asks for a report, produce per campaign for the period:
impressions, clicks, CTR, spend, CPC, conversions (if tracking exists),
cost per conversion, plus the ad-level top three by clicks and any ad still
`in_review` or `rejected`. Compare with the previous equal period when the
user wants trend. Put the table in a .md file, not in chat, when it is a
client deliverable.
