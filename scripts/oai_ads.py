#!/usr/bin/env python3
"""
oai_ads.py - thin CLI for the OpenAI Advertiser API (https://api.ads.openai.com/v1).

Standard library only. Key resolution order:
  --key KEY  >  --account NAME (from ~/.config/openai-ads/keys.json)  >  $OPENAI_ADS_API_KEY

Money flags (--lifetime, --daily, --max-bid) are in account currency and converted
to integer micros. --json / --json-file bodies are sent as-is (already micros) and
override flag-derived fields.

Run with --help or `<command> --help` for usage. Add --dry-run to print the request
instead of sending it.
"""
import argparse
import datetime as dt
import hashlib
import json
import mimetypes
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid

DEFAULT_BASE = "https://api.ads.openai.com/v1"
KEYS_FILE = os.path.expanduser("~/.config/openai-ads/keys.json")


# ----------------------------------------------------------------------------- helpers
def die(msg, code=1):
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(code)


def to_micros(value):
    """'12.50' -> 12500000. Accepts int/float/str with comma or dot."""
    if value is None:
        return None
    s = str(value).strip().replace(",", ".")
    try:
        return int(round(float(s) * 1_000_000))
    except ValueError:
        die(f"not a number: {value}")


def date_to_unix(value, tz_name=None):
    """YYYY-MM-DD[THH:MM] -> unix seconds. Uses zoneinfo when tz_name is given."""
    if value is None:
        return None
    if str(value).isdigit():
        return int(value)
    fmt = "%Y-%m-%dT%H:%M" if "T" in value else "%Y-%m-%d"
    naive = dt.datetime.strptime(value, fmt)
    tz = None
    if tz_name:
        try:
            from zoneinfo import ZoneInfo
            tz = ZoneInfo(tz_name)
        except Exception:
            tz = None
    aware = naive.replace(tzinfo=tz or dt.timezone.utc)
    return int(aware.timestamp())


def load_json_arg(inline, path):
    if inline and path:
        die("use --json or --json-file, not both")
    if inline:
        try:
            return json.loads(inline)
        except json.JSONDecodeError as e:
            die(f"--json is not valid JSON: {e}")
    if path:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def deep_merge(base, override):
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            deep_merge(base[k], v)
        else:
            base[k] = v
    return base


def prune(d):
    """Drop None values recursively so optional flags do not send nulls."""
    if isinstance(d, dict):
        return {k: prune(v) for k, v in d.items() if v is not None}
    if isinstance(d, list):
        return [prune(x) for x in d]
    return d


def out(obj):
    print(json.dumps(obj, indent=2, ensure_ascii=False))


def md_table(rows, columns=None):
    if not rows:
        print("(no rows)")
        return
    columns = columns or list(rows[0].keys())
    print("| " + " | ".join(columns) + " |")
    print("|" + "|".join(" --- " for _ in columns) + "|")
    for r in rows:
        print("| " + " | ".join(str(r.get(c, "")) for c in columns) + " |")


# ----------------------------------------------------------------------------- client
class Client:
    def __init__(self, key, base, dry_run=False, verbose=False):
        self.key = key
        self.base = base.rstrip("/")
        self.dry_run = dry_run
        self.verbose = verbose

    def request(self, method, path, body=None, query=None, headers=None, multipart=None):
        url = self.base + path
        if query:
            # allow repeated keys: query is a list of (k, v)
            url += ("&" if "?" in url else "?") + urllib.parse.urlencode(query, doseq=True)
        hdrs = {"Authorization": f"Bearer {self.key}", "Accept": "application/json"}
        if headers:
            hdrs.update(headers)
        data = None
        if multipart is not None:
            boundary = "----oaiads" + uuid.uuid4().hex
            data = encode_multipart(multipart, boundary)
            hdrs["Content-Type"] = f"multipart/form-data; boundary={boundary}"
        elif body is not None:
            data = json.dumps(body).encode("utf-8")
            hdrs["Content-Type"] = "application/json"

        if self.dry_run or self.verbose:
            shown = {k: ("Bearer ***" if k == "Authorization" else v) for k, v in hdrs.items()}
            print(f"--> {method} {url}", file=sys.stderr)
            print(f"    headers: {json.dumps(shown)}", file=sys.stderr)
            if body is not None:
                print(f"    body: {json.dumps(body, ensure_ascii=False)}", file=sys.stderr)
            if multipart is not None:
                print(f"    multipart fields: {[k for k, _ in multipart]}", file=sys.stderr)
            if self.dry_run:
                return {"dry_run": True, "method": method, "url": url, "body": body}

        req = urllib.request.Request(url, data=data, method=method, headers=hdrs)
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                raw = resp.read()
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as e:
            raw = e.read().decode("utf-8", "replace")
            try:
                parsed = json.loads(raw)
            except json.JSONDecodeError:
                parsed = raw
            hint = ""
            if e.code == 401:
                hint = " (API key missing, invalid or revoked; create one in Ads Manager > Settings)"
            elif e.code == 403:
                hint = " (feature not enabled for this ad account, or key lacks the scope; only OpenAI can enable it)"
            elif e.code == 429:
                hint = " (rate limit: 600/min per endpoint, 1200/min overall)"
            print(f"HTTP {e.code} on {method} {path}{hint}", file=sys.stderr)
            out(parsed)
            sys.exit(2)
        except urllib.error.URLError as e:
            die(f"network error: {e.reason}")

    # convenience wrappers
    def get(self, path, query=None):
        return self.request("GET", path, query=query)

    def post(self, path, body=None, idempotency_key=None, query=None):
        headers = {}
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key
        return self.request("POST", path, body=body, headers=headers, query=query)

    def create(self, path, body, key_override=None):
        """POST with an Idempotency-Key derived from the body so retries do not duplicate."""
        body = prune(body)
        key = key_override or ("auto-" + hashlib.sha256((path + json.dumps(body, sort_keys=True)).encode()).hexdigest()[:40])
        return self.post(path, body, idempotency_key=key)

    def list_all(self, path, query=None, limit=100, max_items=5000):
        query = list(query or [])
        items, after = [], None
        while True:
            q = query + [("limit", str(limit))] + ([("after", after)] if after else [])
            page = self.get(path, q)
            data = page.get("data", []) if isinstance(page, dict) else []
            items.extend(data)
            if not page.get("has_more") or not data or len(items) >= max_items:
                return items
            after = page.get("last_id") or data[-1].get("id")
            if not after:
                return items


def encode_multipart(fields, boundary):
    lines = []
    for name, value in fields:
        lines.append(f"--{boundary}".encode())
        if isinstance(value, tuple):  # (filename, bytes, content_type)
            filename, content, ctype = value
            lines.append(f'Content-Disposition: form-data; name="{name}"; filename="{filename}"'.encode())
            lines.append(f"Content-Type: {ctype}".encode())
            lines.append(b"")
            lines.append(content)
        else:
            lines.append(f'Content-Disposition: form-data; name="{name}"'.encode())
            lines.append(b"")
            lines.append(str(value).encode())
    lines.append(f"--{boundary}--".encode())
    lines.append(b"")
    return b"\r\n".join(lines)


def resolve_key(args):
    if args.key:
        return args.key
    if args.account:
        keys = {}
        if os.path.exists(KEYS_FILE):
            with open(KEYS_FILE) as f:
                keys = json.load(f)
        if args.account in keys:
            return keys[args.account]
        if args.dry_run:
            print(f"note: no key for '{args.account}' in {KEYS_FILE}; continuing because --dry-run", file=sys.stderr)
            return "dry-run-key"
        if not keys:
            die(f"{KEYS_FILE} not found; create it as {{\"{args.account}\": \"<api key>\"}}")
        die(f"account '{args.account}' not in {KEYS_FILE}; known: {', '.join(keys)}")
    env = os.environ.get("OPENAI_ADS_API_KEY")
    if env:
        return env
    if args.dry_run:
        return "dry-run-key"
    die("no API key: pass --key, --account NAME (keys.json) or set OPENAI_ADS_API_KEY")


# ----------------------------------------------------------------------------- commands
def cmd_account(c, a):
    out(c.get("/ad_account"))


def cmd_brand(c, a):
    body = prune({"name": a.name, "url": a.url, "favicon_file_id": a.favicon_file_id})
    if not body:
        die("give at least one of --name, --url, --favicon-file-id")
    out(c.post("/ad_account/brand", body))


def cmd_micros(c, a):
    print(to_micros(a.amount))


def utm_value(name):
    """House convention: spaces become underscores, only characters that break a
    query string are percent-encoded. Keeps case as written."""
    v = "_".join(name.strip().split())
    return urllib.parse.quote(v, safe="-_.~:/,()!*'@$;=")


def cmd_utm(c, a):
    variant = a.variant.strip().upper()
    if variant not in ("A", "B", "C"):
        die("--variant must be A or B (C only when the user explicitly asks for a third ad)")
    print("utm_source=chatgpt&utm_medium=cpc&utm_campaign=%s&utm_term=%s&utm_content=%s"
          % (utm_value(a.campaign), utm_value(a.adgroup), variant))


def cmd_geo(c, a):
    out(c.get("/geo_lookup/search", [("q", a.query), ("limit", str(a.limit))]))


def cmd_upload(c, a):
    if bool(a.url) == bool(a.file):
        die("give exactly one of --url or --file")
    if a.url:
        body = prune({"image_url": a.url, "purpose": a.purpose})
        out(c.post("/upload", body))
        return
    path = a.file
    with open(path, "rb") as f:
        content = f.read()
    ctype = mimetypes.guess_type(path)[0] or "application/octet-stream"
    fields = [("file", (os.path.basename(path), content, ctype))]
    if a.purpose:
        fields.append(("purpose", a.purpose))
    out(c.request("POST", "/upload", multipart=fields))


def status_actions(c, a, prefix):
    ident = a.id
    if a.action == "get":
        q = [("include", "serving_issues")] if getattr(a, "issues", False) else None
        out(c.get(f"{prefix}/{ident}", q))
    elif a.action in ("activate", "pause", "archive"):
        if a.action == "archive" and not a.yes:
            die("archive is irreversible; re-run with --yes")
        out(c.post(f"{prefix}/{ident}/{a.action}"))
    elif a.action == "preview":
        out(c.post(f"{prefix}/{ident}/preview"))
    else:
        die(f"unknown action {a.action}")


# --- campaigns
def campaign_body_from_flags(a, existing_tz=None):
    body = {
        "name": a.name,
        "status": a.status,
        "description": a.description,
        "bidding_type": a.bidding,
        "objective": a.objective,
        "budget": prune({
            "lifetime_spend_limit_micros": to_micros(a.lifetime),
            "daily_spend_limit_micros": to_micros(a.daily),
        }) or None,
        "start_time": date_to_unix(a.start, a.tz),
        "end_time": date_to_unix(a.end, a.tz),
    }
    targeting = {}
    if a.countries:
        targeting.setdefault("locations", {})["countries"] = [x.strip().upper() for x in a.countries.split(",") if x.strip()]
    if a.locations:
        targeting.setdefault("locations", {})["include"] = [{"id": x.strip()} for x in a.locations.split(",") if x.strip()]
    if a.audiences:
        targeting["custom_audiences"] = {"ids": [x.strip() for x in a.audiences.split(",") if x.strip()]}
    if a.exclude_audiences:
        targeting["excluded_custom_audiences"] = {"ids": [x.strip() for x in a.exclude_audiences.split(",") if x.strip()]}
    if a.platforms:
        targeting["platforms"] = {"included": [x.strip() for x in a.platforms.split(",") if x.strip()]}
    if targeting:
        body["targeting"] = targeting
    if a.conversion_event:
        body["conversion_event_setting_ids"] = [a.conversion_event]
    if a.utm:
        body["landing_page_configuration"] = {"query_string_template": a.utm}
    return prune(body)


def cmd_campaigns(c, a):
    if a.action == "list":
        q = [("include", "serving_issues")] if a.issues else []
        if a.name_filter:
            q.append(("name", a.name_filter))
        items = c.list_all("/campaigns", q)
        if a.table:
            md_table([{
                "id": i.get("id"), "name": i.get("name"), "status": i.get("status"),
                "bidding": i.get("bidding_type"), "mode": i.get("mode"),
                "lifetime": (i.get("budget") or {}).get("lifetime_spend_limit_micros"),
                "daily": (i.get("budget") or {}).get("daily_spend_limit_micros"),
                "issues": ",".join(x.get("code", "") for x in i.get("serving_issues", []) or []),
            } for i in items])
        else:
            out(items)
    elif a.action == "create":
        if not a.name:
            die("--name required")
        if not (a.lifetime or a.daily or a.json or a.json_file):
            die("a budget is required: --lifetime and/or --daily (account currency)")
        if a.bidding == "conversions" and not a.conversion_event and not (a.json or a.json_file):
            die("--bidding conversions needs --conversion-event ces_...")
        body = deep_merge(campaign_body_from_flags(a), load_json_arg(a.json, a.json_file))
        body.setdefault("status", "paused")
        out(c.create("/campaigns", body, a.idempotency_key))
    elif a.action == "update":
        body = campaign_body_from_flags(a)
        body.pop("status", None) if a.status is None else None
        body = deep_merge(body, load_json_arg(a.json, a.json_file))
        if not body:
            die("nothing to update")
        out(c.post(f"/campaigns/{a.id}", body))
    else:
        status_actions(c, a, "/campaigns")


# --- ad groups
def read_hints(a):
    hints = list(a.hint or [])
    if a.hints_file:
        with open(a.hints_file, encoding="utf-8") as f:
            hints += [ln.strip() for ln in f if ln.strip() and not ln.startswith("#")]
    return hints or None


def adgroup_body_from_flags(a):
    bidding = prune({
        "billing_event_type": a.billing,
        "strategy": a.strategy,
        "max_bid_micros": to_micros(a.max_bid),
    })
    body = {
        "campaign_id": a.campaign,
        "name": a.name,
        "status": a.status,
        "description": a.description,
        "context_hints": read_hints(a),
        "bidding_config": bidding or None,
    }
    if a.feed:
        ps = {"product_feed_id": a.feed}
        if a.filters:
            ps["filters"] = json.loads(a.filters)
        body["product_set"] = ps
    if a.utm:
        body["landing_page_configuration"] = {"query_string_template": a.utm}
    return prune(body)


def cmd_adgroups(c, a):
    if a.action == "list":
        q = [("include", "serving_issues")] if a.issues else []
        if a.campaign:
            q.append(("campaign_id", a.campaign))
        items = c.list_all("/ad_groups", q)
        if a.table:
            md_table([{
                "id": i.get("id"), "name": i.get("name"), "status": i.get("status"),
                "billing": (i.get("bidding_config") or {}).get("billing_event_type"),
                "max_bid_micros": (i.get("bidding_config") or {}).get("max_bid_micros"),
                "hints": len(i.get("context_hints") or []),
                "issues": ",".join(x.get("code", "") for x in i.get("serving_issues", []) or []),
            } for i in items])
        else:
            out(items)
    elif a.action == "create":
        if not (a.campaign and a.name):
            die("--campaign and --name required")
        if not a.billing and not (a.json or a.json_file):
            die("--billing impression|click required")
        body = deep_merge(adgroup_body_from_flags(a), load_json_arg(a.json, a.json_file))
        body.setdefault("status", "paused")
        out(c.create("/ad_groups", body, a.idempotency_key))
    elif a.action == "update":
        body = adgroup_body_from_flags(a)
        body.pop("campaign_id", None)
        body = deep_merge(body, load_json_arg(a.json, a.json_file))
        if not body:
            die("nothing to update")
        out(c.post(f"/ad_groups/{a.id}", body))
    else:
        status_actions(c, a, "/ad_groups")


# --- ads
def ad_body_from_flags(a):
    creative = prune({
        "type": a.type,
        "title": a.title,
        "body": a.body,
        "target_url": a.url,
        "file_id": a.file_id,
        "price": a.price,
    })
    if a.crop:
        parts = [float(x) for x in a.crop.split(",")]
        if len(parts) != 4:
            die("--crop needs x,y,width,height as fractions 0-1")
        creative["image_crop"] = dict(zip(("x", "y", "width", "height"), parts))
    if creative.get("title") is not None and not (3 <= len(creative["title"]) <= 50):
        die(f"title must be 3-50 chars, got {len(creative['title'])}")
    if creative.get("body") is not None and len(creative["body"]) > 100:
        die(f"body must be <=100 chars, got {len(creative['body'])}")
    body = {
        "ad_group_id": a.adgroup,
        "name": a.name,
        "status": a.status,
        "creative": creative or None,
    }
    if a.utm:
        body["landing_page_configuration"] = {"query_string_template": a.utm}
    return prune(body)


def cmd_ads(c, a):
    if a.action == "list":
        q = [("include", "serving_issues")] if a.issues else []
        if a.adgroup:
            q.append(("ad_group_id", a.adgroup))
        items = c.list_all("/ads", q)
        if a.table:
            md_table([{
                "id": i.get("id"), "name": i.get("name"), "status": i.get("status"),
                "review": i.get("review_status"),
                "reason": (i.get("review") or {}).get("reason"),
                "title": (i.get("creative") or {}).get("title"),
                "issues": ",".join(x.get("code", "") for x in i.get("serving_issues", []) or []),
            } for i in items])
        else:
            out(items)
    elif a.action == "create":
        if not (a.adgroup and a.name and a.title):
            die("--adgroup, --name, --title required")
        ctype = a.type or "chat_card"
        a.type = ctype
        if ctype == "chat_card" and not (a.url and a.file_id) and not (a.json or a.json_file):
            die("chat_card needs --url and --file-id (upload the image first)")
        if a.body is None:
            a.body = ""
        body = deep_merge(ad_body_from_flags(a), load_json_arg(a.json, a.json_file))
        body.setdefault("status", "paused")
        out(c.create("/ads", body, a.idempotency_key))
    elif a.action == "update":
        body = ad_body_from_flags(a)
        body.pop("ad_group_id", None)
        body = deep_merge(body, load_json_arg(a.json, a.json_file))
        if not body:
            die("nothing to update")
        out(c.post(f"/ads/{a.id}", body))
    else:
        status_actions(c, a, "/ads")


# --- tree
def cmd_tree(c, a):
    inc = [("include", "serving_issues")] if a.issues else []
    acct = c.get("/ad_account")
    if c.dry_run:
        return
    rv = (acct.get("review") or {})
    print(f"ACCOUNT {acct.get('id')}  {acct.get('name')}  {acct.get('currency_code')}  {acct.get('timezone')}"
          f"  status={acct.get('status')}  brand_review={rv.get('status')}"
          + (f" ({rv.get('reason')})" if rv.get('reason') else ""))
    campaigns = c.list_all("/campaigns", inc)
    if a.campaign:
        campaigns = [x for x in campaigns if x.get("id") == a.campaign]
    for cp in campaigns:
        b = cp.get("budget") or {}
        bud = []
        if b.get("lifetime_spend_limit_micros") is not None:
            bud.append(f"lifetime={b['lifetime_spend_limit_micros'] / 1e6:.2f}")
        if b.get("daily_spend_limit_micros") is not None:
            bud.append(f"daily={b['daily_spend_limit_micros'] / 1e6:.2f}")
        issues = ",".join(x.get("code", "") for x in cp.get("serving_issues", []) or [])
        tgt = cp.get("targeting") or {}
        loc = tgt.get("locations") or {}
        geo = ",".join((loc.get("countries") or []) + [x.get("id", "") for x in (loc.get("include") or [])]) or "all"
        print(f"  CAMPAIGN {cp.get('id')}  [{cp.get('status')}]  {cp.get('name')}  bidding={cp.get('bidding_type')}"
              f"  {' '.join(bud)}  geo={geo}" + (f"  mode={cp.get('mode')}" if cp.get('mode') else "")
              + (f"  ISSUES: {issues}" if issues else ""))
        for g in c.list_all("/ad_groups", inc + [("campaign_id", cp["id"])]):
            bc = g.get("bidding_config") or {}
            bid = f"{bc.get('billing_event_type')}"
            if bc.get("max_bid_micros") is not None:
                bid += f" max_bid={bc['max_bid_micros'] / 1e6:.4f}"
            if bc.get("strategy"):
                bid += f" {bc['strategy']}"
            issues = ",".join(x.get("code", "") for x in g.get("serving_issues", []) or [])
            print(f"    ADGROUP {g.get('id')}  [{g.get('status')}]  {g.get('name')}  {bid}"
                  f"  hints={len(g.get('context_hints') or [])}" + (f"  ISSUES: {issues}" if issues else ""))
            for ad in c.list_all("/ads", inc + [("ad_group_id", g["id"])]):
                cr = ad.get("creative") or {}
                rv = ad.get("review") or {}
                issues = ",".join(x.get("code", "") for x in ad.get("serving_issues", []) or [])
                print(f"      AD {ad.get('id')}  [{ad.get('status')}/{ad.get('review_status')}"
                      + (f":{rv.get('reason')}" if rv.get('reason') else "") + f"]  {ad.get('name')}"
                      f"  \"{cr.get('title')}\"" + (f"  ISSUES: {issues}" if issues else ""))


# --- audiences
def cmd_audiences(c, a):
    if a.action == "list":
        q = [("intended_use", a.intended_use)] if a.intended_use else []
        items = c.list_all("/custom_audiences", q)
        if a.table:
            md_table([{"id": i.get("id"), "name": i.get("name"), "status": i.get("status"),
                       "matched_users": i.get("matched_user_count_range"),
                       "revision": i.get("membership_revision")} for i in items])
        else:
            out(items)
    elif a.action == "get":
        out(c.get(f"/custom_audiences/{a.id}"))
    elif a.action == "archive":
        if not a.yes:
            die("archive is irreversible; re-run with --yes")
        out(c.post(f"/custom_audiences/{a.id}/archive"))


# --- conversions
def time_range(since, until, tz=None):
    tr = {"type": "date_range", "since": since, "until": until}
    if tz:
        tr["timezone"] = tz
    return tr


def cmd_conversions(c, a):
    if a.action == "pixels":
        out(c.list_all("/conversions/pixels"))
    elif a.action == "events":
        items = c.list_all("/conversions/event_settings")
        if a.table:
            md_table([{"id": i.get("id"), "name": i.get("name"), "event_type": i.get("event_type"),
                       "custom": i.get("custom_event_name"), "window": i.get("attribution_window_days"),
                       "campaigns": len(i.get("campaigns") or []), "archived": i.get("archived")} for i in items])
        else:
            out(items)
    elif a.action == "create-pixel":
        if not a.name:
            die("--name required")
        out(c.post("/conversions/pixels", {"name": a.name, "client_type": "web"}))
    elif a.action == "create-event":
        if not (a.name and a.type and a.source):
            die("--name, --type and --source clidsrc_... required")
        body = prune({"name": a.name, "event_type": a.type, "custom_event_name": a.custom_name,
                      "attribution_window_days": a.window, "source_ids": [a.source]})
        if a.type == "custom" and not a.custom_name:
            die("--custom-name required for --type custom")
        out(c.post("/conversions/event_settings", body))
    elif a.action == "recent":
        out(c.get("/conversions/events"))
    elif a.action == "insights":
        if not (a.since and a.until):
            die("--since and --until required (YYYY-MM-DD)")
        body = prune({
            "aggregation_level": a.level,
            "time_granularity": "daily" if a.daily else "none",
            "breakdown": a.breakdown,
            "time_ranges": [time_range(a.since, a.until, a.tz)],
            "entity_ids": [x.strip() for x in a.ids.split(",")] if a.ids else None,
            "group_by_entity": True,
            "include_zero_rows": a.zero or None,
        })
        res = c.post("/conversions/insights", body)
        rows = res.get("data") if isinstance(res, dict) else None
        if a.table and rows is not None:
            md_table(rows)
        else:
            out(res)


# --- insights
def cmd_insights(c, a):
    if not (a.since and a.until):
        die("--since and --until required (YYYY-MM-DD)")
    scope = a.scope or "ad_account"
    if scope == "ad_account":
        path = "/ad_account/insights"
    else:
        kind, _, ident = scope.partition(":")
        paths = {"campaign": "/campaigns/{}/insights", "adgroup": "/ad_groups/{}/insights", "ad": "/ads/{}/insights"}
        if kind not in paths or not ident:
            die("--scope must be ad_account | campaign:ID | adgroup:ID | ad:ID")
        path = paths[kind].format(ident)
    level = a.level or ("ad_account" if scope == "ad_account" else scope.split(":")[0].replace("adgroup", "ad_group"))
    gran = a.granularity or "daily"
    if a.fields:
        fields = [x.strip() for x in a.fields.split(",") if x.strip()]
    else:
        fields = ([] if gran == "none" else ["metadata.readable_time"]) + [f"{level}.id", f"{level}.name"]
        if a.segment:
            seg_meta = {"country": ["country.name"], "device": ["device.type"],
                        "product": ["product.feed_id", "product.item_id", "product.title"]}[a.segment]
            fields += seg_meta + [f"{a.segment}.impressions", f"{a.segment}.clicks", f"{a.segment}.spend"]
        else:
            fields += [f"{level}.{m}" for m in ("impressions", "clicks", "spend", "ctr", "cpc")]
    q = [("time_granularity", gran), ("aggregation_level", level),
         ("time_ranges[]", json.dumps(time_range(a.since, a.until, a.tz)))]
    q += [("fields[]", f) for f in fields]
    for f in a.filter or []:
        q.append(("filters[]", f))
    for s in a.sort or []:
        q.append(("sort[]", s))
    if a.segment:
        q.append(("segments[]", a.segment))
        if a.segment_first:
            q += [("override_segment_group_order[]", a.segment), ("override_segment_group_order[]", level)]
    if a.include:
        q.append(("includes[]", a.include))
    rows = c.list_all(path, q, limit=min(a.max_rows, 2000), max_items=a.max_rows)
    if c.dry_run:
        return
    if a.table:
        md_table(rows)
    else:
        out(rows)


# --- feeds
def cmd_feeds(c, a):
    if a.action == "list":
        out(c.list_all("/feeds"))
    elif a.action == "uploads":
        out(c.get("/feeds/uploads"))
    elif a.action == "products":
        body = prune({"filters": json.loads(a.filters) if a.filters else None, "limit": a.limit})
        out(c.post(f"/feeds/{a.id}/products/query", body))
    elif a.action == "create":
        body = prune({"name": a.name, "countries": [x.strip().upper() for x in a.countries.split(",")] if a.countries else None})
        out(c.post("/feeds", body))


# --- raw
def cmd_raw(c, a):
    body = load_json_arg(a.json, a.json_file) if (a.json or a.json_file) else None
    query = []
    for kv in a.query or []:
        k, _, v = kv.partition("=")
        query.append((k, v))
    headers = {}
    if a.idempotent or a.idempotency_key:
        headers["Idempotency-Key"] = a.idempotency_key or ("auto-" + uuid.uuid4().hex)
    multipart = None
    if a.form:
        multipart = []
        for kv in a.form:
            k, _, v = kv.partition("=")
            if v.startswith("@"):
                p = v[1:]
                with open(p, "rb") as f:
                    content = f.read()
                multipart.append((k, (os.path.basename(p), content, mimetypes.guess_type(p)[0] or "application/octet-stream")))
            else:
                multipart.append((k, v))
    out(c.request(a.method.upper(), a.path, body=body, query=query or None, headers=headers, multipart=multipart))


# ----------------------------------------------------------------------------- argparse
def build_parser():
    p = argparse.ArgumentParser(prog="oai_ads.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--account", help=f"named account in {KEYS_FILE}")
    p.add_argument("--key", help="API key (overrides --account and env)")
    p.add_argument("--base", default=os.environ.get("OPENAI_ADS_API_BASE", DEFAULT_BASE))
    p.add_argument("--dry-run", action="store_true", help="print the request, do not send")
    p.add_argument("--verbose", action="store_true", help="print requests while sending")
    p.add_argument("--tz", default=os.environ.get("OPENAI_ADS_TZ", "Europe/Amsterdam"), help="timezone for date flags")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("account", help="GET /ad_account").set_defaults(fn=cmd_account)

    s = sub.add_parser("brand", help="update account brand (name, url, favicon)")
    s.add_argument("--name"); s.add_argument("--url"); s.add_argument("--favicon-file-id")
    s.set_defaults(fn=cmd_brand)

    s = sub.add_parser("micros", help="convert an amount to micros")
    s.add_argument("amount"); s.set_defaults(fn=cmd_micros)

    s = sub.add_parser("utm", help="print the house UTM string for an ad (no key needed)")
    s.add_argument("--campaign", required=True, help="campaign name"); s.add_argument("--adgroup", required=True, help="ad group name")
    s.add_argument("--variant", required=True, help="A or B")
    s.set_defaults(fn=cmd_utm)

    s = sub.add_parser("geo", help="search targetable locations")
    s.add_argument("query"); s.add_argument("--limit", type=int, default=10); s.set_defaults(fn=cmd_geo)

    s = sub.add_parser("upload", help="upload an image (chat card or favicon)")
    s.add_argument("--url"); s.add_argument("--file")
    s.add_argument("--purpose", choices=["account_favicon"])
    s.set_defaults(fn=cmd_upload)

    s = sub.add_parser("tree", help="print account > campaigns > ad groups > ads")
    s.add_argument("--campaign"); s.add_argument("--issues", action="store_true", help="include serving_issues")
    s.set_defaults(fn=cmd_tree)

    # campaigns
    s = sub.add_parser("campaigns", help="campaign operations")
    s.add_argument("action", choices=["list", "get", "create", "update", "activate", "pause", "archive"])
    s.add_argument("id", nargs="?")
    s.add_argument("--name"); s.add_argument("--description"); s.add_argument("--status", choices=["active", "paused", "archived"])
    s.add_argument("--lifetime", help="lifetime budget in account currency"); s.add_argument("--daily", help="daily budget in account currency")
    s.add_argument("--bidding", choices=["impressions", "clicks", "conversions"]); s.add_argument("--objective", choices=["reach", "clicks", "conversions"])
    s.add_argument("--countries", help="comma list, e.g. NL,BE"); s.add_argument("--locations", help="comma list of geo ids")
    s.add_argument("--audiences", help="comma list caud_ ids to include"); s.add_argument("--exclude-audiences", help="comma list caud_ ids to exclude")
    s.add_argument("--platforms", help="comma list of web,ios_app,android_app")
    s.add_argument("--conversion-event", help="ces_ id for conversions bidding")
    s.add_argument("--start", help="YYYY-MM-DD[THH:MM]"); s.add_argument("--end", help="YYYY-MM-DD[THH:MM]")
    s.add_argument("--utm", help="query_string_template appended to landing URLs")
    s.add_argument("--json"); s.add_argument("--json-file"); s.add_argument("--idempotency-key")
    s.add_argument("--issues", action="store_true"); s.add_argument("--name-filter"); s.add_argument("--table", action="store_true")
    s.add_argument("--yes", action="store_true", help="confirm archive")
    s.set_defaults(fn=cmd_campaigns)

    # ad groups
    s = sub.add_parser("adgroups", help="ad group operations")
    s.add_argument("action", choices=["list", "get", "create", "update", "activate", "pause", "archive"])
    s.add_argument("id", nargs="?")
    s.add_argument("--campaign"); s.add_argument("--name"); s.add_argument("--description"); s.add_argument("--status", choices=["active", "paused", "archived"])
    s.add_argument("--billing", choices=["impression", "click"]); s.add_argument("--strategy", choices=["fixed_bid", "maximize_clicks", "maximize_conversions"])
    s.add_argument("--max-bid", help="max bid in account currency (omit for AutoBid)")
    s.add_argument("--hint", action="append", help="context hint (repeatable)"); s.add_argument("--hints-file", help="one hint per line")
    s.add_argument("--feed", help="product_feed_id for product_set"); s.add_argument("--filters", help="JSON array of product set filters")
    s.add_argument("--utm"); s.add_argument("--json"); s.add_argument("--json-file"); s.add_argument("--idempotency-key")
    s.add_argument("--issues", action="store_true"); s.add_argument("--table", action="store_true"); s.add_argument("--yes", action="store_true")
    s.set_defaults(fn=cmd_adgroups)

    # ads
    s = sub.add_parser("ads", help="ad operations")
    s.add_argument("action", choices=["list", "get", "create", "update", "activate", "pause", "archive", "preview"])
    s.add_argument("id", nargs="?")
    s.add_argument("--adgroup"); s.add_argument("--name"); s.add_argument("--status", choices=["active", "paused", "archived"])
    s.add_argument("--type", choices=["chat_card", "product_ad_template"])
    s.add_argument("--title", help="3-50 chars"); s.add_argument("--body", help="<=100 chars")
    s.add_argument("--url", help="target_url (chat_card)"); s.add_argument("--file-id", help="file_id from upload (chat_card)")
    s.add_argument("--price", help="price text or {{product.price}}"); s.add_argument("--crop", help="x,y,width,height fractions")
    s.add_argument("--utm"); s.add_argument("--json"); s.add_argument("--json-file"); s.add_argument("--idempotency-key")
    s.add_argument("--issues", action="store_true"); s.add_argument("--table", action="store_true"); s.add_argument("--yes", action="store_true")
    s.set_defaults(fn=cmd_ads)

    # audiences
    s = sub.add_parser("audiences", help="custom audiences (read, archive)")
    s.add_argument("action", choices=["list", "get", "archive"]); s.add_argument("id", nargs="?")
    s.add_argument("--intended-use", choices=["targeting", "bid_multiplier"]); s.add_argument("--table", action="store_true"); s.add_argument("--yes", action="store_true")
    s.set_defaults(fn=cmd_audiences)

    # conversions
    s = sub.add_parser("conversions", help="pixels, event settings, conversion insights")
    s.add_argument("action", choices=["pixels", "events", "create-pixel", "create-event", "recent", "insights"])
    s.add_argument("--name"); s.add_argument("--type", help="event_type, e.g. lead_created or custom"); s.add_argument("--custom-name")
    s.add_argument("--source", help="clidsrc_ id"); s.add_argument("--window", type=int, default=30)
    s.add_argument("--level", default="campaign", help="aggregation level for insights"); s.add_argument("--since"); s.add_argument("--until")
    s.add_argument("--ids", help="comma list of entity ids"); s.add_argument("--daily", action="store_true"); s.add_argument("--breakdown", choices=["device", "country"])
    s.add_argument("--zero", action="store_true"); s.add_argument("--table", action="store_true")
    s.set_defaults(fn=cmd_conversions)

    # insights
    s = sub.add_parser("insights", help="performance insights")
    s.add_argument("--scope", help="ad_account | campaign:ID | adgroup:ID | ad:ID (default ad_account)")
    s.add_argument("--level", choices=["ad_account", "campaign", "ad_group", "ad"], help="row entity")
    s.add_argument("--granularity", choices=["hourly", "daily", "monthly", "none"])
    s.add_argument("--since", help="YYYY-MM-DD"); s.add_argument("--until", help="YYYY-MM-DD")
    s.add_argument("--fields", help="comma list of canonical fields"); s.add_argument("--filter", action="append", help="JSON filter object (repeatable)")
    s.add_argument("--sort", action="append", help="JSON sort object (repeatable)")
    s.add_argument("--segment", choices=["product", "country", "device"]); s.add_argument("--segment-first", action="store_true")
    s.add_argument("--include", choices=["zero_impression_items", "zero_impression_products"])
    s.add_argument("--max-rows", type=int, default=2000); s.add_argument("--table", action="store_true")
    s.set_defaults(fn=cmd_insights)

    # feeds
    s = sub.add_parser("feeds", help="product feeds")
    s.add_argument("action", choices=["list", "uploads", "products", "create"]); s.add_argument("id", nargs="?")
    s.add_argument("--filters", help="JSON array of product set filters"); s.add_argument("--limit", type=int, default=50)
    s.add_argument("--name"); s.add_argument("--countries")
    s.set_defaults(fn=cmd_feeds)

    # raw
    s = sub.add_parser("raw", help="any endpoint: raw METHOD /path [--json ...] [--query k=v ...] [--form k=v|k=@file ...]")
    s.add_argument("method"); s.add_argument("path")
    s.add_argument("--json"); s.add_argument("--json-file"); s.add_argument("--query", action="append"); s.add_argument("--form", action="append")
    s.add_argument("--idempotent", action="store_true", help="add a fresh Idempotency-Key header"); s.add_argument("--idempotency-key")
    s.set_defaults(fn=cmd_raw)
    return p


def main():
    args = build_parser().parse_args()
    if args.cmd in ("micros", "utm"):
        args.fn(None, args)
        return
    key = resolve_key(args)
    client = Client(key, args.base, dry_run=args.dry_run, verbose=args.verbose)
    args.fn(client, args)


if __name__ == "__main__":
    main()
