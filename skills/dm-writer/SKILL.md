---
name: dm-writer
description: "Write personalized DMs per lead and send drafts for approval"
version: 1.0.0
author: Shahedul Islam
license: MIT
required_environment_variables:
  - name: NOTION_API_KEY
    prompt: Notion integration secret
    help: https://www.notion.so/my-integrations
    required_for: reading leads and saving drafts
  - name: NOTION_DATABASE_ID
    prompt: Notion Leads database ID
    help: Created by the notion-crm skill on first run
    required_for: reading leads and saving drafts
metadata:
  hermes:
    tags: [outreach, copywriting, dm, personalization, approval]
    category: lead-machine
---

# DM Writer

Study each qualified lead's profile, then write one short, personal first
message that pitches the right service. Save it to Notion as a draft and send
it to the operator for approval. **Nothing is sent without approval.**

## When to Use
- COO daily pipeline, after qualification (Hot first, then Warm).
- Follow-up Tracker needs a Day 3 or Day 7 follow-up written.
- The operator asks to rewrite a draft.

## Procedure (first DM)
1. Read the business profile: services, offer, proof (results, portfolio),
   tone, language, and the operator's name.
2. Load leads in contact order:
   ```bash
   CRM="$(find ~/.hermes -path '*/notion-crm/scripts/notion_crm.py' 2>/dev/null | head -1)"
   python3 "$CRM" list --status Qualified --tier Hot
   python3 "$CRM" list --status Qualified --tier Warm
   ```
   Take at most the daily draft limit from the business profile (default 10).
3. **Analyse the profile.** Open `profile_url`. Note one or two specific,
   recent things: a post, a product, a milestone, a visible problem from
   `score_reason`. You need a real detail, not a compliment template.
4. **Write the DM** using the structure and examples in
   `templates/dm-examples.md`:
   - Line 1: the specific detail (shows you actually looked)
   - Line 2: the problem you noticed, in their words
   - Line 3: what you would do about it (the `service_pitch`), with one proof point
   - Line 4: a soft, easy question (no hard sell, no meeting link in DM 1)
   - 300-450 characters for Instagram and TikTok; up to 700 for email or YouTube business email
   - Write in the lead's language (Bangla, English, Banglish) as their content does
5. Save the draft:
   ```bash
   python3 "$CRM" update REF --json '{"dm_draft": "...", "status": "Draft Ready"}'
   ```
6. Send the operator one numbered approval list (see format below).

## Approval list format
```
📝 DM drafts for approval (5)

1. FitWithRafi · Instagram · 82 Hot · ref 3f9a1c2b
   https://www.instagram.com/fitwithrafi/
   "Hi Rafi! Your 8-week transformation posts are..."

2. ...

Reply: approve 1 3 · edit 2: <new text> · skip 4 · approve all
```

## Handling the operator's answer
- `approve N` → `python3 "$CRM" approve REF`
- `edit N: <text>` → `python3 "$CRM" approve REF --dm "<text>"`
- `skip N` → leave as `Draft Ready`, or `close REF --status "Not a Fit"` if they say so
- `approve all` → approve each listed ref
Then remind the operator: send the approved DMs from their own account, and
reply `sent N` (or `sent all`) when done, so the follow-up clock starts
(`python3 "$CRM" mark-sent REF`).

## Follow-up messages (called by Follow-up Tracker)
- **Day 3 (follow-up 1):** 1-2 lines. New value, not "just checking in": a
  quick idea, a mini example, or a relevant result. End with a yes/no question.
- **Day 7 (follow-up 2, last):** 1-2 lines. Friendly close-the-loop: "Should I
  close this out, or is it worth a quick chat next week?" No guilt, no pressure.
Save with `update REF --json '{"dm_draft": "..."}'` without changing `status`.

## Rules
- Never claim results, clients or numbers that are not in the business profile.
- No fake familiarity ("long-time fan"), no spammy hooks, no ALL CAPS, max 1 emoji.
- One message per lead per step. Never write to someone marked `Do Not Contact`.

## Pitfalls
- Generic openers ("Love your content!") get ignored. If you cannot find a
  real detail, say so in the list instead of faking one.
- Long DMs on Instagram look like spam. Stay inside the character limit.

## Verification
Each drafted lead shows `Draft Ready` with a `dm_draft` in Notion, and the
operator received one numbered list.
