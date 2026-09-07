# Custom audiences, conversion tracking, and conversion-optimized campaigns

## Custom audiences

Feature-gated: a 403 on `POST /custom_audiences` or on campaign targeting
with audiences means OpenAI has not enabled it for this account. Say so and
stop; only their representative can enable it.

Legal first: only first-party lists the client has consent to use for
advertising. No purchased or broker lists (Ad Tools Terms). Get the client
to confirm the legal basis before uploading.

Flow:

```bash
# 1. file: one identifier type, UTF-8, csv or txt, optional header
#    email | phone_number (E.164) | email_sha256 | phone_number_sha256
oai raw POST /uploads --form file=@customers.csv --form purpose=custom_audience   # → file_id
# 2. create
oai raw POST /custom_audiences --json '{"name":"Klanten 2025","file_id":"oaisdmntci_...","identifier_type":"email","filename":"customers.csv","mimetype":"text/csv","file_size":123456}'
# 3. wait 20-30 min, poll
oai audiences get caud_...            # status: processing → ready | too_small | failed
```

Only `status: ready` counts. About 25,000 matched users are needed;
uploading 25,000 rows does not guarantee that. Counts come back as ranges
(`under_25k`, `25k_100k`, ...).

Use in a campaign (include, exclude, or both; exclusions win):

```bash
oai campaigns create --name "Bestaande klanten uitsluiten" --status paused --lifetime 300 --countries NL \
  --json '{"targeting":{"locations":{"countries":["NL"]},"excluded_custom_audiences":{"ids":["caud_..."]}}}'
```

Bid multipliers on an ad group raise or lower the bid for members without
changing eligibility (`bid_multiplier_micros` 100000–10000000 = 0.1x–10x;
highest matching multiplier wins):

```bash
oai adgroups create --campaign cmpn_... --name "Hot leads 2x" --status paused --billing click --max-bid 0.80 \
  --json '{"bidding_config":{"billing_event_type":"click","max_bid_micros":800000,"custom_audience_bid_multipliers":[{"custom_audience_id":"caud_...","bid_multiplier_micros":2000000}]}}'
```

Membership changes (`/add`, `/remove`, `/replace`, `/merge`) require an
`Idempotency-Key` header and return an operation to poll. The script adds
the key automatically on `raw POST` when you pass `--idempotent`.

## Conversion tracking

Two sources: the browser pixel and the server-side Conversions API. OpenAI
says the Conversions API is more reliable; use both with a shared event id
when possible. Setup through the API:

```bash
oai conversions create-pixel --name "acme-hr.example"                # → id clidsrc_..., pixel_id
oai conversions create-event --name "Contactformulier" --type lead_created --source clidsrc_... --window 30
oai conversions events                                          # list settings, see which campaigns use them
```

Custom event:

```bash
oai conversions create-event --name "Offerte" --type custom --custom-name offerte_aangevraagd --source clidsrc_...
```

Server-side key (shown once, store in the client's secret manager, never
in chat):

```bash
oai raw POST /conversions/api_keys --json '{"name":"acme production"}'
```

### Pixel snippet for the client's site

```html
<script>
  (function (w, d, s, u) {
    if (w.oaiq) return;
    var q = function () { q.q.push(arguments); }; q.q = []; w.oaiq = q;
    var js = d.createElement(s); js.async = true; js.src = u;
    var f = d.getElementsByTagName(s)[0]; f.parentNode.insertBefore(js, f);
  })(window, document, "script", "https://bzrcdn.openai.com/sdk/oaiq.min.js");
  oaiq("init", { pixelId: "<PIXEL-ID>" });
</script>
```

Then on conversion:

```js
oaiq("measure", "lead_created", { type: "customer_action" });
oaiq("measure", "order_created", { type: "contents", amount: 2599, currency: "EUR" });
oaiq("measure", "custom", { type: "custom" }, { custom_event_name: "offerte_aangevraagd" });
```

Amounts are integers in minor units (cents). CSP: allow
`https://bzrcdn.openai.com` in script-src and `https://bzr.openai.com` in
connect-src and img-src. Optional `user` object on init with
`email_sha256`, `external_id_sha256`, `country`, `city`, `zip_code`
improves matching; hashes lowercase hex, never raw email.

Via GTM: a Custom HTML tag with the snippet on all pages, a second Custom
HTML tag with the `measure` call on the form-submit trigger. Consent mode
applies like any other marketing tag.

### Conversions API (server side)

```bash
curl -X POST "https://bzr.openai.com/v1/events?pid=<PIXEL-ID>" \
  -H "Authorization: Bearer <CONVERSIONS_API_KEY>" -H "Content-Type: application/json" \
  -d '{"validate_only": false, "events": [{
        "id": "lead_98765", "type": "lead_created", "timestamp_ms": 1757260800000,
        "source_url": "https://acme-hr.example/contact/bedankt/", "action_source": "web",
        "user": {"email_sha256": "...", "country": "NL", "ip_address": "...", "user_agent": "..."},
        "data": {"type": "customer_action"}
      }]}'
```

Batches up to 1,000; `timestamp_ms` within the last 7 days; the whole batch
fails if one event is invalid, so use `validate_only: true` first. `oppref`
is OpenAI's click identifier; the pixel captures it automatically, a server
integration has to read it from the landing URL and pass it along.

Debug what arrives: `oai raw GET /conversions/events`.

## Conversion-optimized campaigns (oCPC)

Requirements:
- Account has conversion bidding enabled (403 "Conversion bidding is not
  enabled" otherwise).
- Exactly one active standard event setting as goal. `custom` events are
  not allowed as the optimization goal.
- Tracking live and sending events; give it a week of data before
  switching a client's main budget to oCPC.

```bash
oai campaigns create --name "Acme HR leads oCPC" --status paused --lifetime 500 --countries NL \
  --bidding conversions --conversion-event ces_...
oai adgroups create --campaign cmpn_... --name "Werkdruk" --status paused \
  --billing click --max-bid 25 --hints-file hints.txt
```

`max_bid_micros` on an oCPC ad group is the target cost per action; billing
still happens per valid click. `bidding_type` and the event id are
immutable: to optimize toward another event, create a new campaign. Product
feed oCPC works the same with `mode: product_feed` and `product_feed_id`.

Read results with `oai conversions insights --level campaign --since ...
--until ...` next to `oai insights`; cost per conversion is spend divided by
conversions. Same-day numbers are preliminary.
