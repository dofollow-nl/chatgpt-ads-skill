# Creative and context hints for ChatGPT ads

ChatGPT ads are matched to conversations, not queries. The auction weighs
the ad group's `context_hints`, the creative text and the landing page
against the live chat. Good hints and a landing page that says the same
thing as the card matter more than the bid.

## Context hints

Hints are free-form sentences describing the situation a user is in when
the ad is relevant. Up to 2,000 per ad group; 8 to 25 well-chosen ones beat
hundreds of keyword-like fragments.

Write hints as the user's situation or intent, in the language the target
users chat in (Dutch users chat in Dutch, so write Dutch hints for Dutch
campaigns; add a few English ones if the audience mixes languages):

Good:
- "leidinggevende vraagt hoe hij een gesprek over verzuim moet voeren"
- "hr-manager zoekt een incompany training over werkdruk voor teamleiders"
- "gebruiker wil weten wat draagkracht en draaglast betekenen voor zijn team"
- "medewerker vraagt advies over re-integratie tweede spoor na langdurige ziekte"

Weak (keyword style, too generic, or about the advertiser instead of the user):
- "training"
- "HR"
- "Acme HR is een HR-dienstverlener in Gelderland"

Patterns that work:
- One hint per distinct job-to-be-done. Split "werkdruk" and "verzuim"
  into separate ad groups if the creative differs.
- Include the role of the person ("teamleider", "HR-adviseur",
  "ondernemer met 20 medewerkers") when the offer is B2B.
- Cover the moment before the purchase, not just the purchase: questions
  people ask ChatGPT while diagnosing the problem.
- Mirror the client's existing search demand: top organic queries from
  Search Console and top GA4 landing pages are a cheap source of hints.
- Exclude by omission. There is no negative hint; if a topic attracts the
  wrong crowd, do not describe it.

## Title and body

- Title: 3 to 50 characters. Body: up to 100 characters. The script
  enforces this; count before you write.
- Title states the outcome or the offer; body states who it is for and one
  proof or specific. No exclamation-mark stacking, no ALL CAPS.
- Match the landing page headline. Mismatch hurts relevance and review.
- Two or three variants per ad group with different angles (problem,
  outcome, social proof). Let the auction choose.
- Dutch copy for Dutch targeting. Keep "je" versus "u" consistent with the
  client's tone of voice.

Examples (a fictional HR firm, Acme HR, selling incompany training):

| Title (≤50) | Body (≤100) |
| --- | --- |
| Grip op werkdruk in je team | Incompany training voor leidinggevenden. Praktisch, direct toepasbaar. |
| Verzuimgesprekken die wél werken | Training op locatie voor teamleiders in zorg en industrie. Vraag een voorstel aan. |
| Het goede gesprek, incompany | Acme HR traint leidinggevenden in Gelderland en daarbuiten. Sinds 1998. |

## Image

- Square. 1024x1024 PNG (JPEG also accepted) under 1 MB is the safe
  spec. Use `image_crop` on the ad (`--crop x,y,w,h` as fractions) when
  the source is not square instead of pre-cropping badly.
- Simple subject, readable at thumbnail size, no small text, brand colour
  present. Photos of people in the client's actual context outperform stock
  abstractions for services.
- One upload can be reused across ads: keep the `file_id`.
- Account favicon is separate: `upload --purpose account_favicon` then
  `brand --favicon-file-id`.

## Landing page

- Public, fast, no login, no interstitial, crawlable by OpenAI's bot,
  favicon present. The reviewer crawls it; most rejections are crawl
  failures.
- Headline should repeat the card's promise. Form or call to action above
  the fold.
- No UTMs in `target_url`. Tagging goes in the ad group's landing page
  query parameters: `utm_source=chatgpt`, `utm_medium=cpc`,
  `utm_campaign=<campaign name>`, `utm_content=<ad group name>` (see
  campaign-creation.md). GA4 will otherwise attribute the traffic to
  chatgpt.com referral or direct.
- Install the measurement pixel on the landing page and the thank-you page
  if conversions matter (see audiences-and-conversions.md).

## Bidding starting points

- `clicks` bidding with `billing_event_type: click` and a fixed
  `max_bid_micros` is the easiest to reason about for lead generation.
  Start around the client's Google Ads CPC and adjust after a week.
- `impressions` bidding pays per impression; bids are in micros per
  impression (60000 = €0.06), so a CPM of €6 is `max_bid_micros: 6000`.
- AutoBid: omit both `strategy` and `max_bid_micros`. Fine for a first
  test when there is no CPC benchmark.
- `conversions` bidding needs tracking first; do not start there.
