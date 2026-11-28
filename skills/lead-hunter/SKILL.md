---
name: lead-hunter
description: "Find creators and businesses on YouTube, Instagram, TikTok"
version: 1.0.0
author: Shahedul Islam
license: MIT
required_environment_variables:
  - name: YOUTUBE_API_KEY
    prompt: YouTube Data API v3 key
    help: https://console.cloud.google.com/apis/library/youtube.googleapis.com
    required_for: YouTube hunting (Instagram and TikTok work without it)
  - name: NOTION_API_KEY
    prompt: Notion integration secret
    help: https://www.notion.so/my-integrations
    required_for: saving leads
  - name: NOTION_DATABASE_ID
    prompt: Notion Leads database ID
    help: Created by the notion-crm skill on first run
    required_for: saving leads
metadata:
  hermes:
    tags: [lead-gen, prospecting, youtube, instagram, tiktok, creators]
    category: lead-machine
---

# Lead Hunter

Find real potential customers (creators, coaches, local businesses, shops)
that match the operator's ideal customer, collect their public profile data,
and save them to the Notion CRM as `New` leads.

## When to Use
- The COO's daily pipeline (aim for the `daily_lead_target` in skill config).
- The operator asks for leads in a niche, city or platform.

## Inputs
Read the business profile first (path in the `coo-orchestrator` skill). Use its
**Ideal customer**, **Platforms**, **Niches**, **Locations** and **Size range**
to build searches. If the COO gave a specific niche or platform, use that.

## Procedure

### 1. Plan searches
Write 3 to 6 narrow searches across the operator's platforms, for example
`fitness coach Dhaka`, `home bakery Chittagong`, `skincare brand Bangladesh`.
Narrow beats broad.

### 2. YouTube (official API)
Use the bundled script `scripts/youtube_search.py`:
```bash
YT="$(find ~/.hermes -path '*/lead-hunter/scripts/youtube_search.py' 2>/dev/null | head -1)"
python3 "$YT" --query "fitness coach" --region BD --max 25 --min-subs 1000 --max-subs 300000 --active-days 60
```
It returns channels with subscribers, last upload date, the description, and
any emails and links the creator published in it. If `YOUTUBE_API_KEY` is
missing, report that to the COO and fall back to web search for YouTube.

### 3. Instagram and TikTok (public web search)
Use your web search tool with searches such as:
- `site:instagram.com "fitness coach" Dhaka`
- `site:tiktok.com "@" "home bakery" Bangladesh`
- `"link in bio" "online course" instagram <niche>`

Open the public profile page or a public listing of it with your web tools to
read the bio, follower count, website link and any published business email.
If a page needs login or shows nothing, keep only what search results show
and lower your confidence in the notes. Never log in to scrape.

### 4. Build each lead
For every real match, create a JSON object with the CRM keys:

```json
{
  "name": "FitWithRafi",
  "platform": "Instagram",
  "handle": "@fitwithrafi",
  "profile_url": "https://www.instagram.com/fitwithrafi/",
  "followers": 48200,
  "niche": "Online fitness coaching",
  "business_type": "Coach / Course",
  "location": "Dhaka, Bangladesh",
  "email": "",
  "website": "https://linktr.ee/fitwithrafi",
  "other_contact": "WhatsApp link in bio",
  "source": "https://www.instagram.com/fitwithrafi/",
  "notes": "Sells 8-week program via DMs. Posts 4x/week. Last post 2 days ago."
}
```

Put useful evidence in `notes`: what they sell, how they take orders or
bookings today, posting frequency, last activity, anything that shows a need
for the operator's service.

### 5. Save to Notion
Write the list to a file in the workspace and add it in one call:
```bash
mkdir -p ~/lead-machine/runs
CRM="$(find ~/.hermes -path '*/notion-crm/scripts/notion_crm.py' 2>/dev/null | head -1)"
python3 "$CRM" add --file ~/lead-machine/runs/hunt-$(date +%F).json
```
Duplicates are skipped automatically.

### 6. Report back
Return to the COO: searches run, leads found per platform, how many were
added vs skipped as duplicates, and any blocked source.

## Rules
- Real data only. Unknown fields stay empty. Every lead needs `source`.
- Business contact info only if the person published it themselves.
- Skip accounts that are obviously too big (celebrities, brands with agencies),
  inactive for 90+ days, private, or outside the operator's countries.

## Pitfalls
- YouTube search costs 100 quota units per query (about 100 searches a day for
  free). Use `--max 25` and fewer, narrower queries.
- Follower counts from search snippets are often out of date. Prefer the
  profile page; otherwise note "approx. from search result".
- `followers` must be a plain number.

## Verification
`notion_crm.py add` prints `created` refs, and `notion_crm.py list --status New`
shows today's leads.
