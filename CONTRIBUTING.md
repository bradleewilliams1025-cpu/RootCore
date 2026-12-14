# Grow a branch

Use Python 3.11+ with SQLite FTS5. Keep the runtime standard-library only. Use synthetic inputs, mock network calls and keep background processes windowless. Run python -S test_roots.py with loopback port 8899 free. Document changes and add a regression test.

* **Channel** — Add a module under channels/ with poll(values) yielding event ID, sender ID and text, plus send(values, text). Register the label, instructions and credential fields in questions.json. Reuse shared allowlist, quiet hours, deduplication and approval checks. Test rejected senders and repeated events.
* **Connector** — Add a catalogue entry in connectors/catalog.json with name, fields, docs, test URL and read flag. Implement provider authentication in services.connector when needed. Keep probes read-only. Mock the provider and never return raw data.
* **Seedbank** — Copy seedbank/store.json with a unique lowercase filename. Set root, types, leader and worker. Check builder.plan for matching and unrelated profiles. Add chat triggers to runtime.proposal if appropriate and test both approval and rejection.
* **Skill** — Follow skills/goal-planning/SKILL.md. Use a name, description, when_to_use and numbered instructions. Test relevant and unrelated prompts. Keep permissions outside the recipe.

Add new public files explicitly to release.FILES. Run python release.py and test the extracted ZIP. Only publish the clean contents of the verified archive.
