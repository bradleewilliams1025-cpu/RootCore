# RootCore 0.3.0-alpha · Trunk

14 December 2026

## Brief 4 · Full company and showcase

- Added Full company to first run, the company wizard and the grow --full CLI. Four executives, 24 departments and 120 individually addressed worker definitions. The Team tab supports filtering, grouping, collapse, live indicators and schedule controls.
- Added the supplied portraits and concept art, five original SVGs, a four-column gallery, refreshed screenshots and the origin story. The Canopy is a roadmap concept. The current dashboard and org chart are actual captures.
- [Ten-minute proof](docs/proof-full-company.md) covers the offline light schedule, process memory, visible windows and job accounting. The separate two-minute stress schedule fell behind. A short yield was added between jobs and the monitor no longer waits on the job lock for its final read.
- Expanded tests cover full preview, conversion from a small team, department and worker counts, dormant and direct work, activation, pausing, rejected IDs and served artwork. The clean Windows suite passed. Team grouping, filtering, collapse state and live rendering were also checked with synthetic UI state. The release allowlist includes all new public assets, this report and the proof harness.
- Retained the existing alpha version. No live gateway restart, production migration or external publication. Use the public ZIP for sharing. The working installation contains private data and development history.

## Brief 3

- Start simple opens Titan chat from either client. Name is optional. The goal becomes the first queued message. Local discovery ranks first-listed models using size tags and RAM, with signed-in Codex and offline planning as options. This is a heuristic. No model is installed.
- The company wizard, saved drafts, legacy profile conversion and Settings remain. Start simple creates only Titan. Settings → Setup → Welcome can expand the team. Titan’s system context uses the profile and roots/titan.md.
- English hiring requests matching the six templates create reviewable Seedbank proposals. Decisions update the job’s Growth Ring and chat. Approved leads and workers persist through rebuild and restart.
- Added the Unix launcher, Apache-2.0 licence, NOTICE, community files, README, generated emblem and clean screenshots. Version comes from VERSION.
- Run python release.py to build dist/RootCore-0.3.0-alpha.zip. Only the explicit public file list ships. The scan rejects email addresses, key patterns, long tokens and machine paths before writing. It recognises two fixed JPEG Huffman sequences. Review release contents manually too.

## Verification and limits

Windows Python 3.12 with site packages disabled. The isolated suite exercises first-run redirect, offline chat within 60 seconds via the API, rejection, approval, ring history, lead addressing and restart. It also checks company setup, migration, scheduler retries, permissions, memory, growth, simulated providers, MCP, backup and restore, CLI, authentication and CSRF. Browser screenshots use synthetic data. The splash is rendered from splash.py. The suite uses temporary project copies on port 8899.

No production restart, account connection, delivery, paid request, live restore, registration or publication. Keep existing private runtime files, historical briefs, logs and backups outside any public checkout. Publish only the verified archive contents.

## Field checks still needed

Time both interactive paths on fresh Windows, macOS and Linux machines. Test a real local brain and fallback, signed-in Codex, owner-only channel delivery, DPAPI across restart and hidden startup under load. Review approvals before enabling schedules. The offline planner returns a template. Ratings influence recipe selection, not factual verification. Budgets are estimates. Skills and MCP require trusted inputs. Backups cover data only. Preserve custom roles and skills separately.
