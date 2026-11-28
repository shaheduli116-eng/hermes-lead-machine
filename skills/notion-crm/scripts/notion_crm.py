#!/usr/bin/env python3
"""
Notion CRM helper for Lead Machine (standard library only).

Every command prints JSON to stdout. Errors print {"ok": false, "error": ...}
and exit with code 1.

Environment:
  NOTION_API_KEY          required
  NOTION_DATABASE_ID      required for everything except `setup`
  NOTION_PARENT_PAGE_ID   only for `setup`

Commands:
  setup [--parent PAGE_ID]           create the Leads database, print its id
  check                              verify key + database + schema
  add  (--json JSON | --file PATH)   add one lead or a list; skips duplicates
  update REF --json JSON             change fields on a lead
  get REF                            one lead
  list [--status S] [--tier T] [--platform P] [--limit N]
  approve REF [--dm TEXT]            mark a drafted message as approved
  mark-sent REF                      the operator sent the current message
  mark-replied REF [--note TEXT]     lead answered: stop follow-ups
  close REF --reason TEXT [--status "Not a Fit"|"Do Not Contact"|"Closed - No Response"]
  due                                leads whose follow-up is due today or earlier
  stats                              counts for the daily report

REF is the short lead id shown in every output (first 8 characters of the
Notion page id), or the full page id.
"""

import argparse
import datetime as dt
import json
import os
import sys
import urllib.error
import urllib.request

API = "https://api.notion.com/v1"
NOTION_VERSION = "2022-06-28"
TEXT_LIMIT = 1900  # Notion caps one rich text object at 2000 characters

STATUSES = [
    "New",
    "Qualified",
    "Draft Ready",
    "Approved",
    "Contacted",
    "Follow-up 1 Sent",
    "Follow-up 2 Sent",
    "Replied",
    "Closed - No Response",
    "Not a Fit",
    "Do Not Contact",
]
ACTIVE_SEQUENCE = ["Contacted", "Follow-up 1 Sent", "Follow-up 2 Sent"]
CLOSED = ["Replied", "Closed - No Response", "Not a Fit", "Do Not Contact"]

# Day 1 = first DM. Day 3 = follow-up 1. Day 7 = follow-up 2.
FOLLOWUP_1_OFFSET = 2  # days after the first DM
FOLLOWUP_2_OFFSET = 6  # days after the first DM

# lead json key -> (Notion property name, property type)
FIELDS = {
    "name": ("Name", "title"),
    "platform": ("Platform", "select"),
    "profile_url": ("Profile URL", "url"),
    "handle": ("Handle", "rich_text"),
    "followers": ("Followers", "number"),
    "niche": ("Niche", "rich_text"),
    "business_type": ("Business Type", "select"),
    "location": ("Location", "rich_text"),
    "email": ("Email", "email"),
    "website": ("Website", "url"),
    "other_contact": ("Other Contact", "rich_text"),
    "score": ("Lead Score", "number"),
    "tier": ("Tier", "select"),
    "needs_service": ("Needs Our Service", "select"),
    "score_reason": ("Score Reason", "rich_text"),
    "service_pitch": ("Service to Pitch", "rich_text"),
    "status": ("Status", "select"),
    "dm_draft": ("DM Draft", "rich_text"),
    "first_contact": ("First Contact", "date"),
    "last_contact": ("Last Contact", "date"),
    "next_follow_up": ("Next Follow-up", "date"),
    "follow_up_stage": ("Follow-up Stage", "number"),
    "source": ("Source", "url"),
    "notes": ("Notes", "rich_text"),
}
READ_ONLY = {"added": ("Added", "created_time")}

SELECT_OPTIONS = {
    "Platform": [("YouTube", "red"), ("Instagram", "pink"), ("TikTok", "gray"),
                 ("Facebook", "blue"), ("LinkedIn", "blue"), ("Website", "green"),
                 ("Other", "default")],
    "Business Type": [("Creator", "purple"), ("Coach / Course", "orange"),
                      ("Local Business", "green"), ("E-commerce", "yellow"),
                      ("Agency", "blue"), ("SaaS / Startup", "pink"),
                      ("Other", "default")],
    "Tier": [("Hot", "red"), ("Warm", "orange"), ("Cold", "blue")],
    "Needs Our Service": [("Yes", "green"), ("Maybe", "yellow"), ("No", "gray")],
    "Status": [(s, c) for s, c in zip(STATUSES, [
        "default", "blue", "yellow", "orange", "purple", "purple", "purple",
        "green", "gray", "gray", "red"])],
}


# --------------------------------------------------------------------------- helpers

def fail(message, code=1):
    print(json.dumps({"ok": False, "error": message}, ensure_ascii=False))
    sys.exit(code)


def out(payload):
    payload = dict(payload)
    payload.setdefault("ok", True)
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def env(name, required=True):
    value = os.environ.get(name, "").strip()
    if required and not value:
        fail(f"{name} is not set. Add it to the profile .env file.")
    return value


def today():
    return dt.date.today()


def iso(day):
    return day.isoformat() if day else None


def parse_day(value):
    if not value:
        return None
    return dt.date.fromisoformat(value[:10])


def request(method, path, body=None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(API + path, data=data, method=method)
    req.add_header("Authorization", "Bearer " + env("NOTION_API_KEY"))
    req.add_header("Notion-Version", NOTION_VERSION)
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")
        try:
            detail = json.loads(detail).get("message", detail)
        except ValueError:
            pass
        hint = ""
        if e.code == 404:
            hint = " (Is the page/database shared with your Notion integration?)"
        elif e.code == 401:
            hint = " (Check NOTION_API_KEY.)"
        fail(f"Notion API {e.code}: {detail}{hint}")
    except urllib.error.URLError as e:
        fail(f"Could not reach Notion: {e.reason}")


def append_note(lead, line):
    """Add a dated line to the notes, keeping the newest text if it gets long."""
    combined = ((lead.get("notes") or "") + "\n" + line).strip()
    return combined[-TEXT_LIMIT:]


def database_id():
    return env("NOTION_DATABASE_ID").replace("-", "")


def text(value):
    value = "" if value is None else str(value)
    return [{"type": "text", "text": {"content": value[:TEXT_LIMIT]}}] if value else []


def to_property(ptype, value):
    if ptype == "title":
        return {"title": text(value)}
    if ptype == "rich_text":
        return {"rich_text": text(value)}
    if ptype == "number":
        if value in (None, ""):
            return {"number": None}
        try:
            return {"number": float(value)}
        except (TypeError, ValueError):
            fail(f"Expected a plain number, got '{value}' (write 12500, not '12.5K').")
    if ptype == "select":
        return {"select": {"name": str(value)[:100]} if value else None}
    if ptype == "url":
        return {"url": value or None}
    if ptype == "email":
        return {"email": value or None}
    if ptype == "date":
        return {"date": {"start": value} if value else None}
    raise ValueError(ptype)


def build_properties(fields):
    props = {}
    unknown = [k for k in fields if k not in FIELDS]
    if unknown:
        fail(f"Unknown field(s): {', '.join(unknown)}. Allowed: {', '.join(FIELDS)}")
    for key, value in fields.items():
        name, ptype = FIELDS[key]
        if key == "status" and value and value not in STATUSES:
            fail(f"Invalid status '{value}'. Use one of: {', '.join(STATUSES)}")
        props[name] = to_property(ptype, value)
    return props


def read_property(prop):
    ptype = prop.get("type")
    value = prop.get(ptype)
    if ptype in ("title", "rich_text"):
        return "".join(part.get("plain_text", "") for part in value or [])
    if ptype == "select":
        return value.get("name") if value else None
    if ptype == "date":
        return value.get("start") if value else None
    if ptype == "number":
        if value is None:
            return None
        return int(value) if float(value).is_integer() else value
    return value


def simplify(page):
    props = page.get("properties", {})
    lead = {"ref": page["id"].replace("-", "")[:8], "id": page["id"], "notion_url": page.get("url")}
    for key, (name, _ptype) in list(FIELDS.items()) + list(READ_ONLY.items()):
        if name in props:
            lead[key] = read_property(props[name])
    return lead


def query(filter_obj=None, sorts=None, limit=None):
    results, cursor = [], None
    while True:
        body = {"page_size": 100}
        if filter_obj:
            body["filter"] = filter_obj
        if sorts:
            body["sorts"] = sorts
        if cursor:
            body["start_cursor"] = cursor
        data = request("POST", f"/databases/{database_id()}/query", body)
        results.extend(data.get("results", []))
        if limit and len(results) >= limit:
            return results[:limit]
        if not data.get("has_more"):
            return results
        cursor = data.get("next_cursor")


def resolve(ref):
    ref = ref.strip().replace("-", "").lower()
    if len(ref) == 32:
        return request("GET", f"/pages/{ref}")
    matches = [p for p in query() if p["id"].replace("-", "").startswith(ref)]
    if not matches:
        fail(f"No lead found with ref '{ref}'.")
    if len(matches) > 1:
        fail(f"Ref '{ref}' matches {len(matches)} leads; use more characters.")
    return matches[0]


def update_page(page_id, fields):
    page = request("PATCH", f"/pages/{page_id}", {"properties": build_properties(fields)})
    return simplify(page)


def load_json_arg(raw):
    try:
        return json.loads(raw)
    except ValueError as e:
        fail(f"Invalid JSON: {e}")


# --------------------------------------------------------------------------- commands

def cmd_setup(args):
    parent = (args.parent or env("NOTION_PARENT_PAGE_ID")).replace("-", "")
    props = {}
    for key, (name, ptype) in FIELDS.items():
        if ptype == "select":
            props[name] = {"select": {"options": [
                {"name": n, "color": c} for n, c in SELECT_OPTIONS.get(name, [])]}}
        elif ptype == "number":
            props[name] = {"number": {"format": "number"}}
        else:
            props[name] = {ptype: {}}
    props["Added"] = {"created_time": {}}
    body = {
        "parent": {"type": "page_id", "page_id": parent},
        "title": text(args.title),
        "properties": props,
    }
    db = request("POST", "/databases", body)
    out({
        "database_id": db["id"].replace("-", ""),
        "url": db.get("url"),
        "next_step": "Add NOTION_DATABASE_ID=<database_id> to the profile .env, then run `check`.",
    })


def cmd_check(_args):
    db = request("GET", f"/databases/{database_id()}")
    have = db.get("properties", {})
    missing = [name for name, _t in FIELDS.values() if name not in have]
    title = "".join(t.get("plain_text", "") for t in db.get("title", []))
    out({"database": title, "url": db.get("url"), "missing_properties": missing,
         "healthy": not missing})


def find_duplicate(lead):
    checks = []
    if lead.get("profile_url"):
        checks.append({"property": "Profile URL", "url": {"equals": lead["profile_url"]}})
    if lead.get("email"):
        checks.append({"property": "Email", "email": {"equals": lead["email"]}})
    if not checks:
        return None
    filt = checks[0] if len(checks) == 1 else {"or": checks}
    found = query(filt, limit=1)
    return found[0] if found else None


def cmd_add(args):
    if args.file:
        with open(os.path.expanduser(args.file), encoding="utf-8") as fh:
            data = json.load(fh)
    elif args.json:
        data = load_json_arg(args.json)
    else:
        fail("Pass --json or --file.")
    leads = data if isinstance(data, list) else [data]
    created, skipped = [], []
    for lead in leads:
        if not lead.get("name") or not (lead.get("profile_url") or lead.get("source")):
            skipped.append({"name": lead.get("name"), "reason": "needs name and profile_url or source"})
            continue
        dup = find_duplicate(lead)
        if dup:
            skipped.append({"name": lead.get("name"), "reason": "duplicate",
                            "existing_ref": dup["id"].replace("-", "")[:8]})
            continue
        lead.setdefault("status", "New")
        page = request("POST", "/pages", {
            "parent": {"database_id": database_id()},
            "properties": build_properties(lead),
        })
        created.append({"ref": page["id"].replace("-", "")[:8], "name": lead["name"]})
    out({"created": created, "skipped": skipped,
         "summary": f"{len(created)} added, {len(skipped)} skipped"})


def cmd_update(args):
    page = resolve(args.ref)
    out({"lead": update_page(page["id"], load_json_arg(args.json))})


def cmd_get(args):
    out({"lead": simplify(resolve(args.ref))})


def cmd_list(args):
    filters = []
    if args.status:
        filters.append({"property": "Status", "select": {"equals": args.status}})
    if args.tier:
        filters.append({"property": "Tier", "select": {"equals": args.tier}})
    if args.platform:
        filters.append({"property": "Platform", "select": {"equals": args.platform}})
    filt = None
    if len(filters) == 1:
        filt = filters[0]
    elif filters:
        filt = {"and": filters}
    pages = query(filt, sorts=[{"property": "Lead Score", "direction": "descending"}],
                  limit=args.limit)
    out({"count": len(pages), "leads": [simplify(p) for p in pages]})


def cmd_approve(args):
    page = resolve(args.ref)
    lead = simplify(page)
    if lead.get("status") in CLOSED:
        fail(f"{lead.get('name')} is closed ({lead.get('status')}); nothing to approve.")
    fields = {"notes": append_note(lead, f"[{iso(today())}] Draft approved.")}
    if args.dm:
        fields["dm_draft"] = args.dm
    if lead.get("status") not in ACTIVE_SEQUENCE:
        fields["status"] = "Approved"
    out({"lead": update_page(page["id"], fields),
         "next_step": "Operator sends the message by hand, then run mark-sent."})


def cmd_mark_sent(args):
    page = resolve(args.ref)
    lead = simplify(page)
    status = lead.get("status")
    now = today()
    if status in CLOSED:
        fail(f"{lead.get('name')} is closed ({status}).")
    if status in ("New", "Qualified", "Draft Ready", "Approved"):
        fields = {"status": "Contacted", "first_contact": iso(now), "last_contact": iso(now),
                  "follow_up_stage": 0,
                  "next_follow_up": iso(now + dt.timedelta(days=FOLLOWUP_1_OFFSET))}
        step = "First DM sent (Day 1). Follow-up 1 due on Day 3."
    elif status == "Contacted":
        first = parse_day(lead.get("first_contact")) or now
        due = max(first + dt.timedelta(days=FOLLOWUP_2_OFFSET), now + dt.timedelta(days=1))
        fields = {"status": "Follow-up 1 Sent", "last_contact": iso(now),
                  "follow_up_stage": 1, "next_follow_up": iso(due)}
        step = "Follow-up 1 sent (Day 3). Follow-up 2 due on Day 7."
    elif status == "Follow-up 1 Sent":
        close_after = int(os.environ.get("LEAD_MACHINE_CLOSE_AFTER_DAYS", "4"))
        fields = {"status": "Follow-up 2 Sent", "last_contact": iso(now),
                  "follow_up_stage": 2,
                  "next_follow_up": iso(now + dt.timedelta(days=close_after))}
        step = f"Follow-up 2 sent (Day 7). Closes as no response after {close_after} more days."
    else:
        fail(f"{lead.get('name')} is at '{status}'; the sequence has no step after it.")
    fields["notes"] = append_note(lead, f"[{iso(now)}] {step}")
    out({"lead": update_page(page["id"], fields), "step": step})


def cmd_mark_replied(args):
    page = resolve(args.ref)
    lead = simplify(page)
    note = f"[{iso(today())}] Replied. Follow-ups stopped."
    if args.note:
        note += " " + args.note
    fields = {"status": "Replied", "next_follow_up": None, "last_contact": iso(today()),
              "notes": append_note(lead, note)}
    out({"lead": update_page(page["id"], fields)})


def cmd_close(args):
    if args.status not in CLOSED:
        fail(f"--status must be one of: {', '.join(CLOSED)}")
    page = resolve(args.ref)
    lead = simplify(page)
    fields = {"status": args.status, "next_follow_up": None,
              "notes": append_note(lead, f"[{iso(today())}] Closed: {args.reason}")}
    out({"lead": update_page(page["id"], fields)})


def cmd_due(_args):
    filt = {"and": [
        {"property": "Next Follow-up", "date": {"on_or_before": iso(today())}},
        {"or": [{"property": "Status", "select": {"equals": s}} for s in ACTIVE_SEQUENCE]},
    ]}
    actions = {"Contacted": "send_follow_up_1", "Follow-up 1 Sent": "send_follow_up_2",
               "Follow-up 2 Sent": "close_no_response"}
    due = []
    for page in query(filt, sorts=[{"property": "Lead Score", "direction": "descending"}]):
        lead = simplify(page)
        lead["action"] = actions[lead["status"]]
        due.append(lead)
    out({"date": iso(today()), "count": len(due), "due": due})


def cmd_stats(_args):
    pages = [simplify(p) for p in query()]
    now = iso(today())
    by_status, by_tier, by_platform = {}, {}, {}
    for lead in pages:
        by_status[lead.get("status") or "None"] = by_status.get(lead.get("status") or "None", 0) + 1
        if lead.get("tier"):
            by_tier[lead["tier"]] = by_tier.get(lead["tier"], 0) + 1
        if lead.get("platform"):
            by_platform[lead["platform"]] = by_platform.get(lead["platform"], 0) + 1
    contacted_total = sum(1 for l in pages if l.get("first_contact"))
    replied = by_status.get("Replied", 0)
    stale_drafts = [
        {"ref": l["ref"], "name": l.get("name")} for l in pages
        if l.get("status") == "Draft Ready" and l.get("added")
        and parse_day(l["added"]) <= today() - dt.timedelta(days=2)
    ]
    out({
        "date": now,
        "total_leads": len(pages),
        "added_today": sum(1 for l in pages if (l.get("added") or "")[:10] == now),
        "first_dms_today": sum(1 for l in pages if l.get("first_contact") == now),
        "follow_ups_sent_today": sum(
            1 for l in pages if l.get("last_contact") == now and l.get("first_contact") != now
            and l.get("status") in ("Follow-up 1 Sent", "Follow-up 2 Sent")),
        "replied_today": sum(1 for l in pages if l.get("status") == "Replied"
                             and l.get("last_contact") == now),
        "replied_total": replied,
        "reply_rate_percent": round(100.0 * replied / contacted_total, 1) if contacted_total else 0.0,
        "awaiting_approval": by_status.get("Draft Ready", 0),
        "approved_not_sent": by_status.get("Approved", 0),
        "follow_ups_due": sum(1 for l in pages if l.get("status") in ACTIVE_SEQUENCE
                              and l.get("next_follow_up") and l["next_follow_up"] <= now),
        "stale_drafts_over_2_days": stale_drafts,
        "by_status": by_status,
        "by_tier": by_tier,
        "by_platform": by_platform,
    })


# --------------------------------------------------------------------------- cli

def main():
    p = argparse.ArgumentParser(description="Lead Machine Notion CRM helper")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("setup")
    s.add_argument("--parent")
    s.add_argument("--title", default="Lead Machine - Leads")
    s.set_defaults(fn=cmd_setup)

    sub.add_parser("check").set_defaults(fn=cmd_check)

    s = sub.add_parser("add")
    s.add_argument("--json")
    s.add_argument("--file")
    s.set_defaults(fn=cmd_add)

    s = sub.add_parser("update")
    s.add_argument("ref")
    s.add_argument("--json", required=True)
    s.set_defaults(fn=cmd_update)

    s = sub.add_parser("get")
    s.add_argument("ref")
    s.set_defaults(fn=cmd_get)

    s = sub.add_parser("list")
    s.add_argument("--status")
    s.add_argument("--tier")
    s.add_argument("--platform")
    s.add_argument("--limit", type=int)
    s.set_defaults(fn=cmd_list)

    s = sub.add_parser("approve")
    s.add_argument("ref")
    s.add_argument("--dm")
    s.set_defaults(fn=cmd_approve)

    s = sub.add_parser("mark-sent")
    s.add_argument("ref")
    s.set_defaults(fn=cmd_mark_sent)

    s = sub.add_parser("mark-replied")
    s.add_argument("ref")
    s.add_argument("--note")
    s.set_defaults(fn=cmd_mark_replied)

    s = sub.add_parser("close")
    s.add_argument("ref")
    s.add_argument("--reason", required=True)
    s.add_argument("--status", default="Closed - No Response")
    s.set_defaults(fn=cmd_close)

    sub.add_parser("due").set_defaults(fn=cmd_due)
    sub.add_parser("stats").set_defaults(fn=cmd_stats)

    args = p.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
