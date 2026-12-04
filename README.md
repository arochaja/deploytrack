# DeployTrack

One place to run the 2026 UWF Computer Devices Refresh. It replaces jumping between the Excel
tracker, the Service Dashboard, Bookings and DubSupport.

```
Verify → Follow Up → Replace → Needs Scheduling → Scheduled → Deployed → Complete
                                  │                  ▲          │            │
                 emails Bookings link,      booking webhook   old device   "close ticket"
                 "create ticket" to-do,     (or demo button)  returned →   to-do
                 reminders every N days,                       Complete
                 then escalates to dept contact
```

## Run it

```sh
./run.sh            # http://127.0.0.1:8000  (API docs at /docs)
./run-demo.sh       # presentation demo: fresh fictional data every start, real tracker untouched
```

Tabs: **Overview** (the lifecycle at a glance, KPIs, charts), **Board** (every deployment by
stage), **All deployments** (table), **To-Do**, **Outbox**, **Activity** and **Settings**.
**▶ Play lifecycle** walks one fake record from request to complete in about 35 seconds,
for presentations. Deep links: `/#tab=board`, `/#d=D257`, `/#play`.

By default it runs in **demo mode** on fake data (`data/demo.db`): 237 made-up staff with
`@example.edu` emails, dates relative to today, and a **↺ Reset demo** button. To use your real
tracker, set `DEMO_MODE=false` in `.env` (data in `data/deploytrack.db`, never reset).

On the **Import / Settings** tab, upload the tracker workbook (`.xlsx`) as it is. DeployTrack reads
its **Master** tab, the one tab that keeps every phase current, and ignores the others. Master has no
REQ#, Tech Assign or DubSupport tag columns, so those stay blank until you fill them in here.
Accessories come from Master's Dock / Video Cables / Keyboard-Mouse Y/N columns. A CSV export of a
tracker tab also works. Rows without an ID are skipped. A user's email defaults to `NETID@uw.edu`.
Shared `UWFTECH` devices get no email. "Deployed" with *Old Device Returned = Yes* imports as
**Complete**. "Ticket Created" is its own stage: the REQ# exists, but the user hasn't been emailed.

The single-file web version (`web/dist/deploytrack.html`) runs on fake data. To build it with the
real tracker instead, run `.venv/bin/python web/build.py --real "<tracker>.xlsx"`. That writes
`web/dist/deploytrack-real.html` with the rows embedded, using the same import rules as above. AI is
switched off on that page, so no staff data goes to an AI service. Edits stay in the viewer's browser.
The file holds real names and NetIDs, so keep it out of git (`web/dist/` is ignored).

Run the tests with `.venv/bin/python tests/test_flow.py && .venv/bin/python tests/test_ai_demo.py`.

## Put it on the web (Render)

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/arochaja/deploytrack)

`render.yaml` sets up one free web service running the full app in **demo mode** with fictional
data. When Render asks, paste an Anthropic API key into `ANTHROPIC_API_KEY`, or leave it empty
to use the offline rules. AI use is capped per visitor per hour (`AI_HOURLY_LIMIT_PER_IP`) and per
day (`AI_DAILY_LIMIT`). Also set a monthly spend limit in the Anthropic Console.

On the free plan the service sleeps after about 15 minutes idle, so the first visit after that
takes about 30 seconds. The demo data starts fresh whenever the service restarts. Never set
`DEMO_MODE=false` on a public deployment.

## What happens automatically

| You do | The app does |
|---|---|
| Set **Needs Scheduling** (one record or bulk) | Emails the user the Bookings link. Adds a *Create ticket* to-do with the ticket text prefilled. Starts the reminder clock. |
| *(nothing — user doesn't book)* | Sends a reminder every `REMINDER_INTERVAL_DAYS`, up to `MAX_REMINDERS` times. After that it emails the **Dept contact email** (cc'ing the user), or flags the record for manual follow-up. |
| User books in Bookings | The record moves to **Scheduled** with the date, and the user gets a confirmation. A cancellation moves it back and sends a "please rebook" email. |
| Set **Deployed** | Adds a *Collect old device* to-do, unless the device has already come back. |
| Mark **Old device returned = Yes** | The record moves to **Complete** and a *Close ticket* to-do is added. |

The **To-Do** tab collects everything that still needs a person: tickets to create or close,
users who aren't responding, devices to collect, missing emails, and today's and tomorrow's
appointments.

## Safety defaults

- `EMAIL_MODE=outbox`: emails are saved and shown in the **Outbox** tab, but **nothing is
  sent**. When you switch to `smtp`, set `REDIRECT_ALL_EMAIL_TO=you@uw.edu` first, so every
  email goes to you while you test with real data.
- ServiceNow is never called directly (you only have agent access). Tickets stay a one-click
  copy, paste and save step.
- The data stays in `data/deploytrack.db` on this machine. It contains staff names and NetIDs,
  so don't commit it or share it.

See `.env.example` for every setting.

## Hooking up Microsoft Bookings (optional, after the demo)

Bookings can't call DeployTrack by itself. A small Power Automate flow can:

1. **Trigger:** *Microsoft Bookings → When an appointment is created*. Point it at your Bookings
   page address. Add a second flow for *When an appointment is cancelled*.
2. **Action:** *HTTP → POST* to `https://<where-deploytrack-runs>/api/bookings/webhook`, with the
   header `X-Webhook-Secret: <BOOKINGS_WEBHOOK_SECRET>` and this body:
   ```json
   {"event": "created", "customer_email": "@{triggerOutputs()?['body/CustomerEmail']}",
    "start": "@{triggerOutputs()?['body/StartDate']}", "end": "@{triggerOutputs()?['body/EndDate']}"}
   ```
   Check the exact field names in the trigger's dynamic content.

Two things to check first:
- **Licensing.** The HTTP action is a *Premium* connector, so find out whether your Power
  Automate license includes it.
- **A public address.** DeployTrack has to be reachable from the internet, not just
  `127.0.0.1`, so it needs to run on a team server or VM.

Until then, use **Booked by phone / in person** (or the demo button) on the record.

## AI features (Purple or Claude)

| Feature | Where | What it does |
|---|---|---|
| **Ask Purple** | header button | Plain-English questions about the deployments ("Who in Phase 2 hasn't booked?", "What's on today?") or the device program ("Will my Surface dock work?", "Can I keep my old computer?"). Deployment IDs in answers are clickable. |
| **Draft a personal follow-up** | record → Purple assist (Needs Scheduling) | Writes a nudge using the person's notes and history. You edit and click Send. |
| **Interpret reply** | record → Purple assist | Paste a user's email reply. Suggests a status, an appointment time, a note and a reply. Nothing changes until you click **Apply**. |

A person approves every AI action. Nothing is sent or changed by the AI on its own.

Program questions are answered from the **MDP FAQ** in `app/faq.md`, converted from
*MDP UWF FAQ V1 - Long Version.pdf*. When the FAQ changes, edit that file. `## ` starts a section,
`### ` starts a question, and the text below a question is its answer. With AI connected, the whole
FAQ goes with each question. Offline, Ask picks the best-matching FAQ answer by keyword, and
questions about people, phases or statuses still go to the tracker data. `GET /api/faq?q=...` returns
the closest FAQ entries, for Purple or other tools.

### Local AI with Ollama (nothing leaves the machine)

Any OpenAI-style server works through `AI_PROVIDER=openai`. On a Mac with 16 GB+ of memory:

```sh
brew install ollama && brew services start ollama
ollama pull qwen2.5:14b
printf 'FROM qwen2.5:14b\nPARAMETER num_ctx 32768\nPARAMETER temperature 0.2\n' > Modelfile
ollama create deploytrack-qwen -f Modelfile   # same weights, room for the FAQ + data (~19k tokens)
```

Then set the Ollama lines shown in `.env.example` and restart. The 32k context matters: Ollama's
default window is smaller and silently drops what doesn't fit. A 14B model answers FAQ questions
well but can miss rows when counting or listing people, so check those on the Board.

### Using Claude instead (works today)

1. Create an API key at [console.anthropic.com](https://console.anthropic.com) under **API Keys**,
   and add a few dollars of credit. A Claude.ai subscription doesn't include API access.
2. In `.env`, set `AI_PROVIDER=claude` and `ANTHROPIC_API_KEY=sk-ant-...`. Restart `./run.sh`.
   The badge should change to **AI: Claude**.

It uses `claude-opus-5-5` through the official `anthropic` SDK, with structured JSON output for
replies and drafts. If the model declines a request, the API retries it on a fallback model
automatically. Check that sending staff data to Claude is allowed under your data policies
before using real records. Demo mode only sends fake people.

### Connecting Purple (personal access token, no admin needed)

DeployTrack *calls* Purple, so it works from your laptop with no hosting:

1. In NebulaOne, go to **Access Tokens → New Token**, and copy it.
2. Open **API reference** and find the chat endpoint: its URL, how the token is sent, and the
   model names.
3. Copy `.env.example` to `.env` and set `AI_PROVIDER=openai`, `AI_BASE_URL`, `AI_CHAT_PATH`,
   `AI_TOKEN` and `AI_MODEL`. Restart `./run.sh`. The header badge should change to **AI: Purple**.

If NebulaOne's request format isn't OpenAI-style, the adapter is the `_chat()` function in
`app/ai.py`, about 30 lines. What's sent to Purple: names, departments, statuses, dates and
notes. Serial numbers aren't sent. A personal token acts as you, so for real team use, ask an
admin for an **API Project**.

Without a token, the AI features run on **offline rules**. They're labelled that way in the UI,
so the demo still works if the connection fails.

## Letting Purple call DeployTrack (later)

The reverse direction: Purple calls DeployTrack's REST API as tools. Give it the OpenAPI spec at `/openapi.json` (the
human-readable version is at `/docs`), and set `API_KEY` so Purple sends `X-API-Key`.

Useful tools:

| Question / command | Endpoint |
|---|---|
| "How is Phase 2 going?" | `GET /api/summary?phase=2` |
| "Who hasn't scheduled yet?" | `GET /api/deployments?status=Needs Scheduling` |
| "What's the status of Jane Doe's laptop?" | `GET /api/deployments?q=jane` then `GET /api/deployments/{id}` |
| "What do I need to do today?" | `GET /api/todo` |
| "Send D150 the scheduling email" | `POST /api/deployments/D150/status` `{"status":"Needs Scheduling","actor":"purple"}` |
| "Note on D150: wants a 2nd monitor" | `POST /api/deployments/D150/notes` |

Purple also needs a reachable address for DeployTrack, not `127.0.0.1`.

## Layout

```
app/main.py          API + serves the UI
app/ai.py            Purple connection, prompts, offline fallback rules
app/faq.md, faq.py   MDP FAQ text and the search Ask uses
app/demo_data.py     fake dataset generator
app/workflow.py      statuses, automations, email wording, reminders, to-do list
app/integrations.py  email (outbox/SMTP) and ServiceNow (manual/email)
app/importer.py      Excel/CSV import + export
app/db.py            SQLite schema
app/static/          web UI
tests/test_flow.py   end-to-end workflow test
```
