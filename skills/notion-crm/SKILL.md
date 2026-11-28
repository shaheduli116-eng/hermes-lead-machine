---
name: notion-crm
description: "Lead Machine CRM: save, update and query leads in Notion"
version: 1.0.0
author: Shahedul Islam
license: MIT
required_environment_variables:
  - name: NOTION_API_KEY
    prompt: Notion integration secret
    help: Create an internal integration at https://www.notion.so/my-integrations
    required_for: every CRM action
  - name: NOTION_DATABASE_ID
    prompt: Notion Leads database ID
    help: Created by `notion_crm.py setup` on first run
    required_for: every CRM action except setup
metadata:
  hermes:
    tags: [crm, notion, leads, pipeline]
    category: lead-machine
---

# Notion CRM (CRM Keeper)

The Notion **Leads** database is the single source of truth for the whole
team. Every lead, score, status, DM draft and follow-up date lives there.
All reads and writes go through one script: `scripts/notion_crm.py`.

## When to Use
- Any time another Lead Machine skill needs to save or read lead data.
- First-time setup of the Leads database.
- The operator asks about a lead, a list of leads, or pipeline numbers.

## Running the script
Find it once per session, then reuse the path:

```bash
CRM="$(find ~/.hermes -path '*/notion-crm/scripts/notion_crm.py' 2>/dev/null | head -1)"
python3 "$CRM" check
```

Every command prints JSON. `"ok": false` means it failed; read `error`.
Each lead has a short `ref` (8 characters). Use it in all later commands and
show it to the operator next to the lead's name.

| Command | What it does |
|---|---|
| `setup [--parent PAGE_ID]` | Create the Leads database under a shared Notion page |
| `check` | Verify key, database and columns |
| `add --json '<lead or list>'` / `add --file leads.json` | Add leads; duplicates (same profile URL or email) are skipped |
| `update REF --json '{"field": value}'` | Change fields |
| `get REF` | One lead |
| `list [--status S] [--tier Hot] [--platform YouTube] [--limit N]` | Leads sorted by score |
| `approve REF [--dm "final text"]` | Operator approved the draft (optionally with edits) |
| `mark-sent REF` | Operator sent the current message; advances the follow-up sequence |
| `mark-replied REF [--note "..."]` | Lead answered; stops follow-ups |
| `close REF --reason "..." [--status "Not a Fit"\|"Do Not Contact"\|"Closed - No Response"]` | Close a lead |
| `due` | Leads whose next follow-up is today or earlier, with the action to take |
| `stats` | Numbers for the daily report |

## Lead fields (JSON keys)
`name` (required), `platform` (YouTube, Instagram, TikTok, Facebook, LinkedIn,
Website, Other), `profile_url`, `handle`, `followers` (plain number),
`niche`, `business_type` (Creator, Coach / Course, Local Business,
E-commerce, Agency, SaaS / Startup, Other), `location`, `email`, `website`,
`other_contact`, `score` (0-100), `tier` (Hot, Warm, Cold), `needs_service`
(Yes, Maybe, No), `score_reason`, `service_pitch`, `status`, `dm_draft`,
`first_contact`, `last_contact`, `next_follow_up` (YYYY-MM-DD),
`follow_up_stage`, `source` (URL where the data came from), `notes`.

## Status flow
`New` → `Qualified` → `Draft Ready` → `Approved` → `Contacted` (Day 1) →
`Follow-up 1 Sent` (Day 3) → `Follow-up 2 Sent` (Day 7) → `Closed - No Response`.
At any point: `Replied`, `Not a Fit`, or `Do Not Contact`.
Only `mark-sent` moves a lead into the follow-up sequence, and it sets the
dates for you. Do not set `first_contact` or `next_follow_up` by hand.

## First-time setup
1. The operator creates a Notion integration, copies the secret into
   `NOTION_API_KEY`, creates an empty page, and shares that page with the
   integration (page menu → Connections).
2. Run `python3 "$CRM" setup --parent <page id>` (or set
   `NOTION_PARENT_PAGE_ID`). It prints `database_id`.
3. Tell the operator to add `NOTION_DATABASE_ID=<id>` to the profile `.env`
   and restart, then run `check` and confirm `"healthy": true`.

## Pitfalls
- 404 errors almost always mean the page or database is not shared with the
  integration.
- `followers` must be a plain number (12500, not "12.5K").
- Long text is cut at about 1,900 characters per field.
- `add` refuses leads without a `name` and a `profile_url` or `source`. That
  is deliberate: no source, no lead.

## Verification
`python3 "$CRM" check` returns `"healthy": true`, and `stats` returns counts.
