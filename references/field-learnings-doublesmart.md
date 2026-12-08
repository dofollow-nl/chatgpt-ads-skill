# Field learnings: Doublesmart webinar (12 November 2026)

Results from two months of testing with 22 advertisers, shared by
Doublesmart in a webinar. Use these as evidence when planning, writing
hints and choosing what to measure. The numbers are theirs, from their
accounts. They are not benchmarks for every client, but they are the best
field data available for this channel so far.

## The main lesson: measure the phase ChatGPT sits in

ChatGPT is where people orient and compare. They buy later, often
somewhere else. If you optimise only for the final purchase, the channel
looks like it does nothing and gets switched off while it was working.

- A publisher of practice material for children optimised for book sales:
  nothing. Optimised for a free demo download: it worked, and those leads
  later became orders. 59 demo download requests for €226.91 and 9 orders
  via the product feed for €106.21. The hard-conversion campaigns had
  1,520 clicks and 0 measured conversions.
- E-bike example: someone asks ChatGPT for advice, sees the ad, books a
  test ride and buys in the shop weeks later. Only by measuring the test
  ride do you see what the channel delivers.
- Default: optimise for a lead, demo, download or appointment, not for
  the purchase, unless the product fits the "much information, small
  purchase" quadrant below.

Conversion measurement in ChatGPT Ads works but is young, unstable and
limited. ChatGPT Ads also reports more results than GA4. Expect a gap
between the two and say so in reports instead of treating it as an error.

## Does ChatGPT Ads fit this client?

Two questions: how much information does the customer need before
choosing, and how big is the purchase?

| | Big purchase | Small purchase |
| --- | --- | --- |
| **Much information** | Best fit (e-bike, kitchen). Optimise for a soft conversion such as an appointment. | Advice then a quick choice (skincare, building materials). Optimise for the purchase. |
| **Little information** | Trust and brand weigh heavily (washing machine, tv). Optimise for soft conversions and returning visits. | People go to Google or a marketplace (jewellery, printer ink). Expect little from ChatGPT Ads. |

## Five lessons

### 1. Start on clicks, switch to conversions once there is data

| Campaign type | Ad groups | CTR | CPC | Conversions |
| --- | --- | --- | --- | --- |
| Clicks | 25 | 1.4% | €1.59 | 14 |
| Conversions | 44 | 1.2% | €1.72 | 84 |
| Impressions | 2 | 0.5% | €2.49 | 0 |

- Without a conversion signal, clicks bidding was more than twice as
  cheap: €0.51 versus €1.24 per click, on the same four ad groups.
- With three measured leads it flipped: conversions €0.93 versus clicks
  €1.29 per click.
- Impressions bidding produced no conversions at all.

How to choose:

1. Start on clicks while nothing is measured yet.
2. Wait for the first measured conversions.
3. Add a conversions campaign alongside it.
4. Let both run side by side for a few weeks, then pause the weaker one
   if needed.

### 2. Describe a buyer, not someone with a question

Cost per click by what the context hint describes:

| Hint describes | CPC | Conversions |
| --- | --- | --- |
| Wants to buy or request | €1.60 | 22 |
| Has a knowledge question | €3.01 | 0 |
| Compares or orients | €3.31 | 0 |

Home batteries: "choosing capacity" cost €11.24 per click, "buying a
plug-in battery" €2.76. ChatGPT works out the kWh question itself; the
ad is not needed there.

How to write the hint:

- Start from someone who is about to buy.
- Name concrete products or situations.
- Add a hard condition (delivery time, no renovation, budget).
- Leave out knowledge questions and comparers.
- Keep it to two to four sentences.

Not like this (knowledge questions, comparers, no clear buyer, no hard
condition):

> Toon advertenties in gesprekken waarin mensen vragen: hoeveel kWh
> thuisbatterij heb ik nodig? Wat is de beste thuisbatterij? Wat zijn de
> voor- en nadelen? Welke merken kan ik vergelijken?

But like this (buyer, concrete product, concrete situation, hard
condition):

> Toon advertenties aan huiseigenaren met zonnepanelen die op het punt
> staan een plug-in thuisbatterij te kopen. Ze willen meer van hun eigen
> stroom opslaan en zoeken een oplossing die zonder grote verbouwing
> geplaatst kan worden. De batterij moet binnen 6 weken leverbaar zijn.

### 3. Specific landing pages beat overview pages

| | Overview page | Specific page |
| --- | --- | --- |
| CTR | 1.6% | 2.5% |
| CPC | €1.46 | €1.00 |

After switching, CTR rose by more than half and CPC fell by almost a
third. Structural changes like this worked; tweaking the wording of an
already good hint did not.

- Per ad group, pick the page that matches exactly.
- Do not send traffic to the homepage or a broad category.
- The promise in the ad must come back on the page immediately.
- Compare CTR and CPC before and after the change.

### 4. A literal title beats a slogan

CTR within the same ad group:

| Title | CTR |
| --- | --- |
| "Spreker verandering" | 1.4% |
| "Impact op je organisatie" | 0.7% |
| "Spreker voor je teamdag" | 1.3% |
| "Boost werkgeluk en succes" | 0.9% |
| "Bedrijfspand verkopen? Binnen 1 week." | 1.1% |
| "Wij kopen uw bedrijfspand" | 0.6% |

Within one ad group CTR differed by up to a factor of two. Space is
short, so be concrete straight away.

- Write a title that literally says what you offer.
- Make a second version with your main promise.
- Run two or three ads per group.
- After four weeks replace the weakest and keep testing with new ads.

### 5. Measure what fits the customer-journey phase

- Set up measurement before the start. In four campaigns the conversion
  event was only connected two to four weeks after launch, and that data
  is lost.
- Use one event per campaign and do not change it.
- Choose a conversion that fits the customer's phase.
- For orientation, optimise for a soft conversion.

## Work bottom-up before advertising

Meet three conditions first:

1. **Measurement in order.** You know which data matters and can steer
   channels on it.
2. **Catch customers well in the buying phase.** Good user experience,
   findable at purchase intent, strong landing pages and good follow-up.
3. **Content that answers the audience's questions.** You know which
   questions the audience asks and the website answers them.

The goal: ChatGPT Ads in the "messy middle". You are visible in the
consideration phase and know how to turn interested visitors into buying
traffic.

## How this changes the workflow

- Plan (SKILL.md step 2): run the fit check above and pick a soft
  conversion for "much information" or "big purchase" clients. Make sure
  the conversion event exists before launch.
- Bidding: start on clicks; add a conversions campaign only once
  conversions are measured. Do not use impressions bidding for
  performance goals.
- Hints: buyer descriptions with a hard condition, 2 to 4 sentences, no
  knowledge or comparison questions. See creative-and-context-hints.md.
- Landing page: the most specific page, never the homepage.
- Titles: literal offer first, promise second.
- Reporting: expect ChatGPT Ads to report more conversions than GA4, and
  judge the channel on the soft conversion, not on last-click sales.
