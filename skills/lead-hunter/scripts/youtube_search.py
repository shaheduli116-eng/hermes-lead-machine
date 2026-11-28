#!/usr/bin/env python3
"""
Find YouTube channels for a niche with the official YouTube Data API v3
(standard library only). Prints a JSON list of candidate leads.

Usage:
  python3 youtube_search.py --query "fitness coach" [--region BD]
                            [--max 25] [--min-subs 1000] [--max-subs 500000]
                            [--active-days 60]

Environment:
  YOUTUBE_API_KEY   required

Quota: one search costs 100 units, channel and upload lookups about 1 unit
each. The free daily quota is 10,000 units, so roughly 50-90 searches a day.
"""

import argparse
import datetime as dt
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

API = "https://www.googleapis.com/youtube/v3"
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
URL_RE = re.compile(r"https?://[^\s<>\"')]+")


def fail(message):
    print(json.dumps({"ok": False, "error": message}))
    sys.exit(1)


def call(endpoint, **params):
    key = os.environ.get("YOUTUBE_API_KEY", "").strip()
    if not key:
        fail("YOUTUBE_API_KEY is not set. Add it to the profile .env file.")
    params["key"] = key
    url = f"{API}/{endpoint}?{urllib.parse.urlencode(params)}"
    try:
        with urllib.request.urlopen(url, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        if e.code == 403 and "quota" in body.lower():
            fail("YouTube API daily quota used up. Try again tomorrow or lower --max.")
        fail(f"YouTube API {e.code}: {body[:300]}")
    except urllib.error.URLError as e:
        fail(f"Could not reach YouTube API: {e.reason}")


def chunks(items, size):
    for i in range(0, len(items), size):
        yield items[i:i + size]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--query", required=True)
    p.add_argument("--region", default="")
    p.add_argument("--max", type=int, default=25)
    p.add_argument("--min-subs", type=int, default=0)
    p.add_argument("--max-subs", type=int, default=0, help="0 = no upper limit")
    p.add_argument("--active-days", type=int, default=0,
                   help="keep only channels that uploaded in the last N days (0 = any)")
    a = p.parse_args()

    search_params = {"part": "snippet", "q": a.query, "type": "channel",
                     "maxResults": min(max(a.max, 1), 50)}
    if a.region:
        search_params["regionCode"] = a.region.upper()
    found = call("search", **search_params)
    ids = [item["snippet"]["channelId"] for item in found.get("items", [])]
    if not ids:
        print(json.dumps({"ok": True, "query": a.query, "count": 0, "leads": []}))
        return

    channels = []
    for group in chunks(ids, 50):
        data = call("channels", part="snippet,statistics,contentDetails", id=",".join(group))
        channels.extend(data.get("items", []))

    cutoff = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=a.active_days) if a.active_days else None
    leads = []
    for ch in channels:
        snip, stats = ch.get("snippet", {}), ch.get("statistics", {})
        subs = None if stats.get("hiddenSubscriberCount") else int(stats.get("subscriberCount", 0))
        if subs is not None:
            if subs < a.min_subs or (a.max_subs and subs > a.max_subs):
                continue

        last_upload = None
        uploads = ch.get("contentDetails", {}).get("relatedPlaylists", {}).get("uploads")
        if uploads:
            pl = call("playlistItems", part="contentDetails", playlistId=uploads, maxResults=1)
            items = pl.get("items", [])
            if items:
                last_upload = items[0]["contentDetails"].get("videoPublishedAt")
        if cutoff and last_upload:
            published = dt.datetime.fromisoformat(last_upload.replace("Z", "+00:00"))
            if published < cutoff:
                continue

        description = snip.get("description", "")
        handle = snip.get("customUrl") or ""
        profile_url = (f"https://www.youtube.com/{handle}" if handle.startswith("@")
                       else f"https://www.youtube.com/channel/{ch['id']}")
        leads.append({
            "name": snip.get("title"),
            "platform": "YouTube",
            "handle": handle,
            "profile_url": profile_url,
            "followers": subs,
            "video_count": int(stats.get("videoCount", 0)),
            "total_views": int(stats.get("viewCount", 0)),
            "last_upload": last_upload,
            "country": snip.get("country"),
            "description": description[:1200],
            "emails_in_description": sorted(set(EMAIL_RE.findall(description))),
            "links_in_description": sorted(set(URL_RE.findall(description)))[:10],
            "source": profile_url,
        })

    print(json.dumps({"ok": True, "query": a.query, "count": len(leads), "leads": leads},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
