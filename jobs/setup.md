# Job: setup (install or update the add-on)

The app's setup and update messages: "Install the attached lightorama-sequencer.zip as a
skill …" or "Replace the lightorama-sequencer skill …".

1. Install it as a skill if your tool installs skills, keeping the whole folder (`SKILL.md`,
   `jobs.json`, `jobs/`, `scripts/`, `assets/`, `references/`). Otherwise unzip it and work from
   the folder, reading `SKILL.md` completely.
2. Run Step 0 (`python scripts/selftest.py`).
3. Answer in **one line** whether everything passed, because the app asks the user exactly that.
   If something failed, say what is missing in plain words and offer to walk them through it.
