Built by a one-person business that runs five brands, an online shop, an app and outreach with **100+ AI workers on one home PC**. RootCore is everything we learned, packaged so you can grow the same thing.

<div align="center">
<img src="assets/emblem.png" width="128" alt="Four Roots tree">
<h1>ROOTCORE</h1>
<strong>Four Roots AI</strong><br>
<em>Four roots. One vision. One legacy.</em>

![License](https://img.shields.io/badge/license-Apache_2.0-e2b75a)
![Version](https://img.shields.io/badge/0.3.0-alpha-e2b75a)
![Python](https://img.shields.io/badge/Python-3.11%2B-3D9BD1)
![Dependencies](https://img.shields.io/badge/dependencies-none-4FA66A)
[![Proven · 120 offline workers](https://img.shields.io/badge/Proven-120_offline-4FA66A)](docs/proof-full-company.md)
![Data](https://img.shields.io/badge/local-first-9A72D8)

**Roadmap vision** · Plant one agent. Grow a full company of 100+ workers.

[Try it in 60 seconds](#try-it-in-60-seconds) · [Meet the roots](#meet-the-four-roots) · [Check compatibility](#connect-everything)

<img src="assets/home.png" width="900" alt="Home with the four leads, Titan chat and activity">
<img src="assets/splash.png" width="45%" alt="Terminal splash rendered from splash.py"> <img src="assets/welcome.png" width="45%" alt="Start simple with an optional name, goal and brain">
</div>

## Plant a seed

RootCore is an open-source, local-first AI operating system. Give Titan a goal, review a draft and decide what deserves a place on your team. Agents can learn from their own work by saving useful procedures and trying variations guided by your feedback. The gateway, queue, memory and approvals live on your machine. A model is optional for exploring the workflow.

## Try it in 60 seconds

Extract the release or clone the repository. Open its folder in a terminal with Python 3.11+ and SQLite FTS5 available. No package installation is needed. The minute starts with Python ready and covers reaching chat. Downloading a model and waiting for a provider take extra time.

| System | Run |
|---|---|
| Windows | Right-click `install.ps1` → **Run with PowerShell**, or use `.\rootcore.cmd setup` |
| macOS | `sh install.sh` |
| Linux | `sh install.sh` |

Choose **Browser** or press Enter for **Terminal**. Both offer the same paths.

1. **Start simple** is the default. Skip your name if you like. Try “Plan my first weekend market.” Review the suggested brain, then open Titan chat. Detection checks the first model reported by each local backend and a signed-in Codex CLI. Local models come first, ranked by size labels and a rough RAM estimate. Choose offline for a fixed planning template.
2. **Build my company** walks through business shape, units, leads, brains, channels, connections, work hours and permissions. Review the tree before building. Setup saves your progress.
3. **Full company** creates a complete offline roster. Each of the four executives has six departments. Each department has a lead and five specialists. Their schedules start off. Select **Team** to explore them.

From a project folder, use `rootcore grow --full` with the Windows launcher or `python3 rootcore.py grow --full` on Unix. Finish any saved setup draft first. On an existing profile this rebuilds the roster, retaining units, saved brain settings and previously enabled Full company schedules. Take a backup before switching modes.

Return to [Home](http://127.0.0.1:8800/) for chat. In **Settings → Setup** revisit any step. To expand a small team, open Welcome, uncheck the small-team option and finish the company preview. Use one gateway per folder and stop older versions before upgrading.

### Explore the company

**[Proven on the light schedule](docs/proof-full-company.md)** · 120 workers each completed one offline job during a ten-minute Windows run. One heavy job ran at a time. Peak process memory was 32.81 MiB. A separate accelerated test built up a backlog. See the report for the limits.

![Full company org chart with four roots and 24 departments](assets/full-company.png)

Search by role, name or skill. Group by executive, department or status. Expand Strategy and try **@Strategy Scout Research a weekend market** in Home. A direct request wakes a dormant worker for one job. The schedule stays off. To run recurring work, choose **Enable** for one worker or **Enable shown** for a filtered group. Check the count and model costs first. The default light template runs every 12 hours outside quiet hours. A configured company cadence overrides it.

## Why grow a team?

| Feature | What you see |
|---|---|
| Company from day one | Units have leads, responsibilities and a reporting tree. |
| RootGrowth | Ratings influence which recipes stay in use. |
| Silent work | Windows uses pythonw and hidden subprocesses. The installer and requested browser are visible. |
| Local-first | You control keys, history and backups. Selected external services receive the data needed for their jobs. |
| Lead continuity | The router tries a backup and labels fallback in chat. If all routes fail, Jobs records the failure. |
| Owner approvals | Review hires, writes and external tool requests. Enabling channels authorises polling and replies. |
| One-minute start | One goal, an optional name and a brain choice get you to Titan. |

## Meet the Four Roots

| ![Titan](assets/roots/titan.jpg) | ![Oak](assets/roots/oak.jpg) | ![Forge](assets/roots/forge.jpg) | ![Sage](assets/roots/sage.jpg) |
|:---:|:---:|:---:|:---:|
| **Titan · CEO** | **Oak · COO** | **Forge · CTO** | **Sage · CFO** |
| 🟡 Gold | 🟢 Green | 🔵 Blue | 🟣 Purple |
| Decisive. Turns a vague goal into the next decision. | Steady. Keeps promises, people and delivery in sync. | Curious. Tests an idea before committing to a design. | Precise. Asks what a plan costs and what could go wrong. |
| “Charting the course…” | “Branching out…” | “Hammering…” | “Tallying…” |
| Strategy, Partnerships, Product, Governance, Innovation, Communications | Content, Outreach, Support, People, Logistics, Quality | Store, Research, Engineering, Infrastructure, Data, Design | Finance, Accounting, Procurement, Pricing, Forecasting, Risk |

*Character art made with AI for Four Roots*

Each root has its own words while a job moves through the queue.

| Phase | Titan | Oak | Forge | Sage |
|---|---|---|---|---|
| Loading | Rising… | Taking root… | Stoking the fire… | Opening the ledger… |
| Reading | Surveying the land… | Drawing water… | Inspecting the steel… | Counting… |
| Thinking | Weighing the realm… | Reading the rings… | Heating the iron… | Balancing the scales… |
| Working | Charting the course… | Branching out… | Hammering… | Tallying… |
| Done | Decreed. | Harvested. | Tempered. | Settled. |

## Build a trunk

```text
                 Branches · units, leads and workers
                   /             |             \
       RootMap · page     Channels        Connectors
                         │
                  RootCore · gateway
                         │
         ┌───────────────┼────────────────┐
   RootWorks          RootMind        RootGuard
 queue + scheduler     memory     approvals + safety
                         │
               RootGrowth · feedback
                         │
              Seedbank · team templates
```

## Spread branches

Tell Titan **“I need someone for my shop.”** Open **Approvals** and review the Store lead and Merchandiser. Approve to add both, then try **@Store Draft a launch checklist**. Reject to leave the team alone. Check **Growth** for the decision. Hiring uses English trigger phrases for store, finance, research, outreach, support and content. Small teams report directly to Titan.

### What the gateway can do

- The splash shows gateway status. **Home** combines chat, model labels, feedback and live activity. **Team** shows the reporting tree. **Units** shows goals and work settings for each business area.
- **Skills**, **Growth** and **Memory** expose procedures, recipe history and editable notes. **Connections** checks provider access. **Approvals** holds pending requests. **Jobs** shows results, retries, traces and audit information.
- **Settings** controls grants, estimated budgets, setup and Doctor. Check storage, scheduler health, local version and model discovery. Wake the scheduler or rescan brains.
- Back up data in Settings. Restore while idle. Restore first takes a safety copy and regenerates roles. Save custom skills separately. Keep backups private.
- The gateway binds to loopback by default. Browser changes require the X-RootCore CSRF header. Set `ROOTCORE_TOKEN` for authentication. Remote binding requires at least 24 characters. Use an encrypted tunnel or HTTPS proxy. Browser login uses owner and the token. Windows protects credentials with DPAPI. Other systems use a 0600 file.
- Run `python rootcore.py` followed by `start`, `stop`, `status`, `setup`, `doctor`, `ask "Plan a launch"` or `skills list`. Use python3 on Unix. Stop when idle. Windows users can optionally run `install-autostart.ps1` for a hidden logon task.

### What agents can do

- Try **Plan a launch with three milestones** as the first goal. The optional demo runs through the queue, recalls notes, selects skills and records a reflection. A lead can delegate one bounded task to a child.
- Per-agent grants distinguish unavailable tools, permitted local work and requests requiring review. Try `/tool list {}`. Grant write access and try `/tool write {"name":"plan.txt","text":"Review the milestones"}`. Review the new file request before approving.
- Tools include workspace reads, drafts, email, calendar, arithmetic, limited shell commands (ls and pwd), HTTPS fetch, RSS and Brave Search. MCP supports discovery and calls over HTTP or trusted Python stdio. A local MCP server runs with your OS rights.
- Private and shared notes use full-text search. Older groups of notes can be compacted. Review proposed SKILL.md procedures before keeping them.
- RootWorks schedules drafts around quiet hours, runs one heavy job at a time and requeues interrupted jobs. A model may request one tool and a follow-up. Approved results enter memory.

## Add a ring every season

![Roadmap from Seed to Forest](assets/growth/seed-to-forest.svg)

### RootGrowth

![Animated cycle of seed trials, ratings, pruning, grafting and lessons](assets/growth/growth-cycle-animated.svg)

[View the static cycle](assets/growth/growth-cycle.svg)


Enable RootGrowth in setup to try **Seeds** on up to 30% of an agent’s jobs. **Grafting** combines settings from strong recipes. **Pruning** retires weaker experiments. **Seasons** track lineage. Each **Growth Ring** records a job and its reflection. Completion, owner ratings (double weight), reviews and tool outcomes influence fitness. Locked genes such as permissions and unit guidance stay outside the recipe.

| Example season | Market launch recipe | Owner feedback |
|---|---|---|
| 1 | Short paragraphs listing launch tasks | Hard to scan at the stall |
| 2 | A Seed tries a checklist | Thumbs up for the checklist |
| 3 | A graft keeps the checklist and tries opening with constraints | Review the result before keeping the procedure |

This example illustrates possible trials. Variations are sampled and feedback scores them.

![Illustrative growth rings showing three lessons](assets/growth/growth-rings.svg)

The seven parts below support the cycle. RootWorks runs the job, RootMind stores context and RootGuard keeps permission decisions with the owner.

![Root system with seven labelled parts](assets/growth/root-system.svg)

## Connect everything

**Tested** means exercised locally or with the stated simulation. **Alpha** means implemented with limited verification. **Planned** means the named capability is unavailable today.

| Brains | Status |
|---|---|
| Offline planning | Tested locally · fixed template |
| Ollama, LM Studio, llama.cpp, Local | Alpha · compatible local servers on ports 11434, 1234, 8080 and 1235 |
| ChatGPT via signed-in Codex CLI | Alpha · sends prompts externally |
| OpenAI, Anthropic, Google Gemini, Mistral, Groq, OpenRouter, DeepSeek, xAI | Alpha · save keys and set positive daily spend and rate before use |

| Channels | Status |
|---|---|
| Web | Tested locally · gateway and setup screens |
| PWA | Alpha · online only, background push planned |
| Telegram | Tested with simulated polling, replies and approvals · live delivery alpha |
| Discord, Slack, Matrix, email, Twilio SMS | Alpha · dedicated private accounts recommended |
| WhatsApp Business, Teams | Alpha · trusted relay required |
| Signal | Alpha · compatible local daemon required |

Use an owner allowlist and private conversations. An approved greeting sends real traffic. Short eligible requests accept `approve 12` or `reject 12` from the same sender and channel. Use the dashboard for email and longer requests.

| Connector catalogue | Scope and status |
|---|---|
| Buffer, Stripe (read-only), Google Drive, Notion, Slack, Discord, WhatsApp Business, Airtable, GitHub, YouTube Data API, Meta Graph, TikTok | Alpha · authenticated read checks and approved summaries |
| Shopify, WooCommerce, Etsy, CJ Dropshipping, Gmail/SMTP, Telegram, Cloudflare R2/S3, n8n webhook, Zapier webhook, Generic REST/webhook | Alpha · catalogue checks fields and provider reachability only. General connector actions planned. |
| MCP server (stdio/http) | Tested with local stdio and simulated HTTP · remote use alpha |
| Brave Search | Alpha · search tool tested with mock responses |

## Roadmap

**Seed 0.1** gateway and splash → **Roots 0.2** team builder → **Trunk 0.3** simple setup, approvals and learning → **Branches** live integration testing → **Canopy** recovery and isolation → **Forest 1.0** stable release after cross-platform validation.

### The Canopy

**Living company map: the concept design for RootMap**

![Concept artwork for the proposed living company map](assets/canopy-map.jpg)

The roadmap brings live workload, approvals and department health into one view. The shipped Team tab is shown above. Version tags beyond Trunk are proposed milestones.

## Honest alpha

Real provider delivery, paid calls, successful DPAPI persistence on all Windows profiles, visual silence under load and macOS/Linux installation still need field testing. Budgets are estimates. Skill checks are structural. A completed answer can still be wrong. There is no general process sandbox. Treat prompts, memory and backups as private.

Open a GitHub issue with the **Bug report** or **Idea** template. Include the OS, Python version and a minimal example with invented data. See [Security](SECURITY.md) for private reports and [Contributing](CONTRIBUTING.md) for channels, connectors, Seedbank packs and skills.

[Apache-2.0](LICENSE) · [Notice](NOTICE). Please give forks their own name and identity.

**Grown by Four Roots Legacy.**
