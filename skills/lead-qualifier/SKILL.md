---
name: lead-qualifier
description: "Score leads 0-100 and pick who to contact first"
version: 1.0.0
author: Shahedul Islam
license: MIT
required_environment_variables:
  - name: NOTION_API_KEY
    prompt: Notion integration secret
    help: https://www.notion.so/my-integrations
    required_for: reading and scoring leads
  - name: NOTION_DATABASE_ID
    prompt: Notion Leads database ID
    help: Created by the notion-crm skill on first run
    required_for: reading and scoring leads
metadata:
  hermes:
    tags: [lead-gen, qualification, scoring, prioritization]
    category: lead-machine
---

# Lead Qualifier

Check every `New` lead, score how good a fit it is for the operator's
services, decide whether they actually need the service, and set the order in
which leads should be contacted.

## When to Use
- Right after the Lead Hunter adds leads (COO daily pipeline).
- The operator asks "who should I contact first?" or wants a lead re-scored.

## Procedure
1. Read the business profile (services, ideal customer, deal breakers).
2. Load the leads to score:
   ```bash
   CRM="$(find ~/.hermes -path '*/notion-crm/scripts/notion_crm.py' 2>/dev/null | head -1)"
   python3 "$CRM" list --status New
   ```
3. For each lead, verify before scoring: open the `profile_url` (or `source`)
   with your web tools and confirm the account exists, is active, and matches
   the notes. If it does not exist or is clearly wrong, close it:
   `python3 "$CRM" close REF --status "Not a Fit" --reason "profile not found"`.
4. Score with the rubric in `references/scoring-rubric.md` (five parts, 100
   points). Write a one-to-two sentence `score_reason` that names the
   evidence, for example: "Sells coaching only through DMs, no booking link,
   48K engaged followers, posts daily. Strong fit for a booking + WhatsApp bot."
5. Decide `needs_service`:
   - **Yes**: clear, visible problem the operator's service solves.
   - **Maybe**: good fit but no visible problem yet.
   - **No**: already solved (has the system), wrong market, or deal breaker.
6. Choose `service_pitch`: the single service from the business profile that
   fits this lead best, in a few words.
7. Set the tier: **Hot** 75-100, **Warm** 50-74, **Cold** below 50.
8. Save:
   ```bash
   python3 "$CRM" update REF --json '{"score": 82, "tier": "Hot", "needs_service": "Yes", "score_reason": "...", "service_pitch": "WhatsApp booking bot", "status": "Qualified"}'
   ```
   Leads with `needs_service` = No, or score below 35: set status `Not a Fit`
   with `close` instead, and say why.
9. Return the **contact order** to the COO: Hot first by score, then Warm by
   score. Cold leads wait unless the operator asks for them.

## Rules
- Score only on evidence you saw. If data is missing, give the lower score for
  that part and say "unverified" in `score_reason`.
- Never raise a score to hit a target number of Hot leads.
- Respect deal breakers in the business profile.

## Pitfalls
- Big follower counts are not automatically good: very large accounts rarely
  answer cold DMs. The rubric caps that.
- An account that already uses an obvious system (booking site, store
  checkout, chatbot) may still be a fit for a better one, but `needs_service`
  is usually Maybe, not Yes.

## Verification
`python3 "$CRM" list --status Qualified` shows the scored leads with scores,
tiers and reasons filled in.
