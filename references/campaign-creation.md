# Campaign creation: chat cards, product feeds, geo, brand review, activation

All commands assume `oai_ads.py --account <name>` (alias it as `oai` in your
head). Amount flags (`--lifetime`, `--daily`, `--max-bid`) are in account
currency and converted to micros by the script; `--json` bodies are raw
micros.

## Prerequisites the account must meet

Check `account` first. The account has its own `review.status` (brand
review). Delivery is blocked while it is not `approved`, and the typical
reason is `missing_favicon`. Fix:

```bash
oai upload --file ./favicon.png --purpose account_favicon   # → file_id
oai brand --name "Acme HR" --url "https://acme-hr.example" --favicon-file-id file_...
```

Other account-level blockers show up in `serving_issues` on any campaign:
payment method missing, persona verification, account paused. Those are
solved in Ads Manager by the account owner, not via the API.

## Standard chat card flow

1. Campaign, paused, with budget and geo.

```bash
oai campaigns create --name "Acme HR incompany NL" --status paused \
  --lifetime 300 --bidding clicks --countries NL \
  --description "Pilot werkdruk/verzuim, sep 2026"
```

Region or DMA targeting instead of a whole country:

```bash
oai geo "Gelderland"            # → id 20000xx type=region
oai campaigns create --name "..." --status paused --lifetime 300 --locations 20000xx,20000yy
```

`--countries` fills `targeting.locations.countries`; `--locations` fills
`targeting.locations.include[].id`. Both can be combined. Omit both for all
locations. Add `--start 2026-09-15` / `--end 2026-10-15` for a flight;
the script converts dates to Unix seconds in the account timezone.

2. Ad group with context hints and bidding.

```bash
oai adgroups create --campaign cmpn_... --name "Werkdruk en verzuim" --status paused \
  --billing click --max-bid 0.60 \
  --hints-file ./hints.txt
```

No `--utm` on the ad group: the UTM string carries the ad variant (A or
B), so it lives on each ad. See "Landing page configuration" below.

`--hint` can be repeated; `--hints-file` takes one hint per line. Leave out
`--max-bid` and `--strategy` for AutoBid. `--billing impression` with a CPM
style bid is the other option (60000 micros = €0.06 per impression in the
official example, so impression bids are tiny numbers).

3. Image, then two ads: variant A and variant B.

```bash
oai upload --file ./card-1024.png                  # or --url https://...
oai ads create --adgroup adgrp_... --name "A - Grip op werkdruk" --status paused \
  --title "Grip op werkdruk in je team" \
  --body "Incompany training voor leidinggevenden. Praktisch en direct toepasbaar." \
  --url "https://acme-hr.example/incompany/" \
  --file-id file_... \
  --utm "$(oai utm --campaign "Acme HR incompany NL" --adgroup "Werkdruk en verzuim" --variant A)"
oai ads create --adgroup adgrp_... --name "B - Verzuimgesprekken" --status paused \
  --title "Verzuimgesprekken die wél werken" \
  --body "Training op locatie voor teamleiders in zorg en industrie. Vraag een voorstel aan." \
  --url "https://acme-hr.example/incompany/" \
  --file-id file_... \
  --utm "$(oai utm --campaign "Acme HR incompany NL" --adgroup "Werkdruk en verzuim" --variant B)"
```

The script refuses titles over 50 and bodies over 100 characters before
sending. **Always exactly two ads per ad group, A and B**, with genuinely
different copy (another angle: problem versus outcome, outcome versus
proof) and the same landing page and image. That is the A/B test;
`utm_content=A` and `utm_content=B` separate them in GA4. Name the ads
`A - ...` and `B - ...` so the tree reads the same way. Add a third only
when the user explicitly asks; when one variant clearly loses, replace it
with a new B rather than leaving it running.

4. Check the tree.

```bash
oai tree --campaign cmpn_... --issues
```

Expect every ad at `review_status: in_review` right after creation. Review
usually takes minutes, sometimes longer.

## Landing page configuration

`landing_page_configuration.query_string_template` at campaign, ad group or
ad level appends a query string to every click URL.

**House convention (always apply, no exceptions):** UTM tagging lives in
these landing page query parameters, set on **every ad** (Ads Manager
shows the field per ad). The ad group and campaign templates stay empty,
because the string carries the ad variant and the docs do not say whether
a lower level merges with or replaces a higher one; one level avoids
duplicate parameters either way. The ad `target_url` stays clean (no
UTMs). Values:

| Parameter | Value |
| --- | --- |
| `utm_source` | `chatgpt` |
| `utm_medium` | `cpc` |
| `utm_campaign` | the campaign name |
| `utm_term` | the ad group name (the audience or theme it targets) |
| `utm_content` | the ad variant: `A` or `B` |

Formatting: spaces become underscores, never `%20`; keep the rest of the
name as written (GA4 is case-sensitive, so be consistent); only `&`, `#`,
`%`, `+` and `?` are percent-encoded. `oai utm` does exactly this and
needs no API key:

```bash
oai utm --campaign "Acme HR incompany NL" --adgroup "Werkdruk en verzuim" --variant A
# utm_source=chatgpt&utm_medium=cpc&utm_campaign=Acme_HR_incompany_NL&utm_term=Werkdruk_en_verzuim&utm_content=A

oai ads create ... --utm "$(oai utm --campaign "Acme HR incompany NL" --adgroup "Werkdruk en verzuim" --variant A)"
# existing ad:
oai ads update ad_... --utm "$(oai utm --campaign "Acme HR incompany NL" --adgroup "Werkdruk en verzuim" --variant B)"
```

Via the MCP: `query_string_template` on `ad_create`; for an existing ad
pass `extra={"landing_page_configuration":{"query_string_template":"..."}}`
to `ad_update`. Build the string with the same rules (underscores, five
parameters, `utm_content` A or B).

The spec documents no template variables such as `{{campaign.name}}`, so
the names are static strings: update every ad's template when a campaign
or ad group is renamed. Never put reserved parameters in `target_url`
(serving issue `reserved_query_params_present`).

## Product-feed flow (catalog ads)

The feed connection itself (hosted URL or SFTP) is set up once in Ads
Manager; the API can create the feed object and read import status but not
paste the URL. See the openai-product-feed-app project for generating the
TSV.

```bash
oai feeds list                                     # → feed_id, product_count, hosted_url_configured
oai feeds products feed_... --filters '[{"field":"brand","operator":"in","values":["Acme"]}]'   # test a product set
oai campaigns create --name "Catalog NL" --status paused --lifetime 500 --bidding clicks \
  --json '{"mode":"product_feed","product_feed_id":"feed_..."}'
oai adgroups create --campaign cmpn_... --name "In stock" --status paused --billing click \
  --json '{"product_set":{"product_feed_id":"feed_...","filters":[{"field":"price","operator":"gte","values":["25"]}]}}'
oai ads create --adgroup adgrp_... --name "Catalog template" --status paused \
  --type product_ad_template --title "{{product.title}}" --body "Bekijk {{product.brand}} bij Acme." --price "{{product.price}}"
```

Product ads take image and URL from the feed item, so no `--file-id` or
`--url`. The ad group inherits the campaign feed when `product_set` is
omitted.

## Conversion-optimized campaigns (oCPC)

Covered in audiences-and-conversions.md. Short version: needs an approved
standard event setting, `--bidding conversions --conversion-event ces_...`
on the campaign, `--billing click` on the ad group, and the choice cannot be
changed later.

## Activation order and what "active" means

Activate bottom-up so nothing serves half-configured:

```bash
oai ads activate ad_...
oai adgroups activate adgrp_...
oai campaigns activate cmpn_...
```

An ad serves only when ad, ad group and campaign are all `active`, the ad
is `review_status: approved`, the account brand review is approved, and
budget remains. `tree --issues` shows the first missing piece per object.

## Pausing, flights, and budget changes

- Pause at campaign level to stop everything at once; ad-level pause to
  rotate creatives.
- Budget: `oai campaigns update cmpn_... --lifetime 450` raises the
  lifetime cap; `--daily 25` adds a daily cap. Both stay in micros in the
  API.
- Account-wide caps per period: `raw POST /ad_account/spend_limit_windows
  --json '{"start_date":"2026-09-01","end_date":"2026-10-01","amount_micros":1000000000}'`
  (end date exclusive).
- Archiving is final. Prefer pause unless the user says archive.

## Handling a rejection

`oai ads get ad_...` shows `review.reason` and often a `screenshot_url` of
what the crawler saw. Map the reason to the fix:

| Reason | Fix on the client side |
| --- | --- |
| crawler_403 / crawler_bot_blocked / crawler_captcha | allow OpenAI's crawler in WAF or bot rules |
| robots_txt | allow the landing path in robots.txt |
| crawler_login_required | public landing page |
| crawler_404 / 410 | fix the URL |
| missing_favicon | serve a favicon on the domain and upload one to the account brand |
| landing_page_unusable / unsupported_content_type | real HTML page, no PDF or redirect chains |

After the fix, update the ad (`oai ads update ad_... --url ...` or any
creative change) to trigger a fresh review, or create a new ad.
