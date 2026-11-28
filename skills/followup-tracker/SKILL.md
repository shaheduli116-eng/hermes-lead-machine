---
name: followup-tracker
description: "Run Day 1/3/7 follow-ups and stop when a lead replies"
version: 1.0.0
author: Shahedul Islam
license: MIT
required_environment_variables:
  - name: NOTION_API_KEY
    prompt: Notion integration secret
    help: https://www.notion.so/my-integrations
    required_for: reading and updating follow-up dates
  - name: NOTION_DATABASE_ID
    prompt: Notion Leads database ID
    help: Created by the notion-crm skill on first run
    required_for: reading and updating follow-up dates
metadata:
  hermes:
    tags: [follow-up, sequence, outreach, crm]
    category: lead-machine
---

# Follow-up Tracker

Keep every contacted lead moving through the sequence until they reply or the
sequence ends:

| Day | Step | Status after the operator sends it |
|---|---|---|
| Day 1 | First DM | `Contacted` |
| Day 3 | Follow-up 1 | `Follow-up 1 Sent` |
| Day 7 | Follow-up 2 (last) | `Follow-up 2 Sent` |
| Day 7 + `close_after_days` (default 4) | No reply | `Closed - No Response` |
| Any day | They reply | `Replied` (sequence stops) |

The dates are calculated by `notion_crm.py mark-sent`; never set them by hand.

## When to Use
- The daily FOLLOW-UP CHECK cron job.
- The operator says a lead replied, or says "sent N".

## FOLLOW-UP CHECK procedure
1. Ask first, check second: before drafting anything, ask the operator in the
   approval message to tell you about any replies they received. Never send a
   follow-up to someone who already answered.
2. Get today's due list:
   ```bash
   CRM="$(find ~/.hermes -path '*/notion-crm/scripts/notion_crm.py' 2>/dev/null | head -1)"
   python3 "$CRM" due
   ```
3. For each due lead, by `action`:
   - `send_follow_up_1` → load the `dm-writer` skill and write the Day 3
     message; save it to `dm_draft`.
   - `send_follow_up_2` → write the Day 7 (last) message; save it to `dm_draft`.
   - `close_no_response` → close it:
     `python3 "$CRM" close REF --reason "No reply after Day 7 follow-up"`.
     This is automatic; just list it in the report.
4. Send the operator one numbered list: lead, platform, step (Day 3 or Day 7),
   profile link, and the draft. Same reply commands as the DM Writer:
   `approve N`, `edit N: ...`, `skip N`, `approve all`, then `sent N`.
5. When the operator says `sent N`, run
   `LEAD_MACHINE_CLOSE_AFTER_DAYS=<close_after_days> python3 "$CRM" mark-sent REF`
   (value from skill config `lead_machine.close_after_days`, default 4). The
   script moves the lead to the next step and sets the next date.

## Replies
When the operator says a lead replied (`replied N`, "Rafi answered", a
screenshot):
```bash
python3 "$CRM" mark-replied REF --note "Interested, wants pricing"
```
If the reply was "not interested" or "stop": use
`close REF --status "Do Not Contact" --reason "<their words>"` instead.
Then suggest a next step to the operator (for example: send pricing, book a
call), but write it only if they ask.

## Rules
- Maximum two follow-ups. Never a third.
- Never follow up a lead marked `Replied`, `Not a Fit` or `Do Not Contact`.
- Follow-ups go out only after approval, same as first DMs.

## Pitfalls
- If the operator approves but never says `sent`, the clock does not start.
  The COO's daily report lists "approved but not sent" so nothing stalls
  silently.
- Missed days are fine: `due` uses "on or before today", so late leads still
  show up the next time it runs.

## Verification
After the check, `python3 "$CRM" due` only lists leads that are waiting on
the operator's approval or `sent` confirmation, never leads that need no action.
