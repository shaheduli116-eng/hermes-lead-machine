# 🤖 Hermes Lead Machine

> A **6-agent AI lead generation team** for [Hermes Agent](https://github.com/NousResearch/hermes-agent).
> It finds creators and businesses on **YouTube, Instagram and TikTok**, scores them, keeps everything in a **Notion CRM**, writes **personalized DMs for your approval**, runs **Day 1 / 3 / 7 follow-ups**, and a **COO agent** manages it all and sends you a **daily report on Telegram**.

![Hermes](https://img.shields.io/badge/Hermes%20Agent-skills-8A2BE2?style=for-the-badge)
![Notion](https://img.shields.io/badge/Notion-CRM-000000?style=for-the-badge&logo=notion&logoColor=white)
![YouTube](https://img.shields.io/badge/YouTube-FF0000?style=for-the-badge&logo=youtube&logoColor=white)
![Instagram](https://img.shields.io/badge/Instagram-E4405F?style=for-the-badge&logo=instagram&logoColor=white)
![TikTok](https://img.shields.io/badge/TikTok-000000?style=for-the-badge&logo=tiktok&logoColor=white)
![Telegram](https://img.shields.io/badge/Telegram-26A5E4?style=for-the-badge&logo=telegram&logoColor=white)

---

## 👥 The team

| # | Agent | Skill | What it does |
|---|---|---|---|
| 1 | 🔎 **Lead Hunter** | `lead-hunter` | Finds creators and businesses on YouTube (official API), Instagram and TikTok (public web search). Collects name, profile link, followers, niche, business type, public contact info |
| 2 | 🎯 **Lead Qualifier** | `lead-qualifier` | Verifies each lead and scores it 0-100 (fit, need, ability to pay, activity, reachability). Decides *needs our service: Yes / Maybe / No* and the contact order |
| 3 | 🗂️ **Notion CRM** | `notion-crm` | One Notion database: name, links, contact info, score, tier, status, DM draft, follow-up dates |
| 4 | ✍️ **DM Writer** | `dm-writer` | Studies each profile and writes a short personal DM for the right service. Sends you a numbered list to approve |
| 5 | 🔁 **Follow-up Tracker** | `followup-tracker` | Day 1 first DM → Day 3 follow-up → Day 7 last follow-up → closes. Stops as soon as someone replies |
| 6 | 🧠 **COO Agent** | `coo-orchestrator` | Assigns work to the others (as subagents), monitors progress, catches problems, sends the daily report |

## 🔄 How a day works

```text
 09:00  COO ─▶ Hunter ─▶ Qualifier ─▶ Notion CRM ─▶ DM Writer ─▶ 📱 "Approve these 10 DMs?"
                                                                     │
          You: "approve 1 2 4" ─▶ you send the DMs ─▶ "sent all" ────┘ (Day 1 clock starts)

 11:00  Follow-up Tracker ─▶ due today? ─▶ Day 3 / Day 7 drafts ─▶ 📱 approval
                                       └─▶ no reply after Day 7 ─▶ closed

 20:00  COO ─▶ 📊 daily report (numbers, problems, top 3 leads, tomorrow's plan)
```

### Status flow in Notion
`New → Qualified → Draft Ready → Approved → Contacted (Day 1) → Follow-up 1 Sent (Day 3) → Follow-up 2 Sent (Day 7) → Closed - No Response`
…or at any time: `Replied` · `Not a Fit` · `Do Not Contact`

## 🛡️ Safe by design
- **You approve every message.** The agents write drafts; you send DMs from your own account. Automated DMs break Instagram/TikTok/YouTube rules and get accounts banned.
- **No invented data.** Every lead keeps its source link; unknown fields stay empty.
- **Public info only.** No logging in to scrape, no guessed emails.
- **"Stop" means stop.** Anyone who says no is marked `Do Not Contact` forever.

## 🚀 Install

### 1. Install Hermes Agent
```bash
curl -fsSL https://hermes-agent.nousresearch.com/install.sh | bash
```

### 2. Install this team as a Hermes profile
```bash
hermes profile install github.com/shaheduli116-eng/hermes-lead-machine --alias
```

### 3. Add your keys
```bash
cp ~/.hermes/profiles/leadmachine/.env.EXAMPLE ~/.hermes/profiles/leadmachine/.env
```
| Key | Where to get it | Needed |
|---|---|---|
| `NOTION_API_KEY` | [notion.so/my-integrations](https://www.notion.so/my-integrations) → New integration | ✅ |
| `NOTION_PARENT_PAGE_ID` | Create an empty Notion page, **share it with your integration**, copy its ID from the URL | first run |
| `YOUTUBE_API_KEY` | [Google Cloud → YouTube Data API v3](https://console.cloud.google.com/apis/library/youtube.googleapis.com) | recommended |
| Model key | Anthropic / OpenRouter / any provider (`hermes model`) | ✅ |

### 4. Connect Telegram (for approvals and reports)
```bash
leadmachine gateway setup
leadmachine gateway start
```

### 5. First run
```bash
leadmachine chat
```
Say: **"Set up Lead Machine."** The COO will:
1. Copy the business profile template to `~/lead-machine/business.md` and help you fill it in (your services, prices, ideal customer, real proof).
2. Create the Notion Leads database and tell you the `NOTION_DATABASE_ID` to add to `.env`.
3. Check the three daily jobs (09:00 pipeline, 11:00 follow-ups, 20:00 report).

## 💬 Commands (Telegram or CLI)

| You say | What happens |
|---|---|
| `approve 1 3` · `approve all` | Drafts approved |
| `edit 2: <your text>` | Your version is saved and approved |
| `skip 4` | Not sent |
| `sent 1` · `sent all` | Follow-up clock starts / moves to the next step |
| `replied Rafi` | Follow-ups stop, lead marked Replied |
| `hunt fitness coaches on TikTok` | Extra hunting run |
| `status` | Report right now |
| `pause` · `resume` | Stop or restart the daily jobs |

## 📁 What's inside

```text
SOUL.md                     COO persona + hard rules
config.yaml                 model + settings (daily target, close-after days)
cron/jobs.json              09:00 pipeline · 11:00 follow-ups · 20:00 report
skills/
  coo-orchestrator/         orchestration, health checks, problem detection, daily report
    templates/              business-profile.md, daily-report.md
  lead-hunter/              hunting procedure + scripts/youtube_search.py
  lead-qualifier/           scoring procedure + references/scoring-rubric.md
  notion-crm/               CRM procedure + scripts/notion_crm.py (stdlib only)
  dm-writer/                DM procedure + templates/dm-examples.md
  followup-tracker/         Day 1 / 3 / 7 sequence + reply handling
```

## 🔧 Customize
- **Your offer, niches, locations, tone:** `~/lead-machine/business.md`
- **Scoring weights:** `skills/lead-qualifier/references/scoring-rubric.md`
- **DM style:** `skills/dm-writer/templates/dm-examples.md`
- **Daily target / close-after days:** `config.yaml`
- **Schedule:** `leadmachine cron list` / `leadmachine cron edit <id>`

## ⚠️ Status
v1.0. The skills, scripts and schedule are complete, but they have **not yet been run end-to-end against live Notion and YouTube accounts**. Run the first day with a small target (5 leads) and check each step. Issues and PRs welcome.

---

Built by **[Shahedul Islam](https://github.com/shaheduli116-eng)**, AI Automation Builder 🤖 · MIT License
