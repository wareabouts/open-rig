# Open Gimbal

- New to the project or handing it off? Start with [PROJECT-OVERVIEW.md](PROJECT-OVERVIEW.md) for the hardware, control paths, tested features and repository map.

- Before changing the planning app, read [docs/APP.md](docs/APP.md) for the module map, schema semantics, live/simulation boundary and hardware milestones.
- Keep Posed Path and camera tracking in simulation. In the hosted controller, physical manual movement requires a rig connection and an explicit switch to Live base in Remote Control. On-rig Teach playback is a separate firmware path.
- When Alex asks to check feedback, run `python3 bugs.py` first. Notes are numbered and anchored by component/element/point ID. Read the surrounding component, fix the described outcome, and report each note's outcome. Use `--all`, `--sent`, or `--done ID` for triage; mark done after the fix is available in the running app.
- For simulated captures, run `node research/replay_rehearsal.mjs CAPTURE.json` before diagnosing trajectory errors. Real serial journals are in runs/ and are not simulation captures.
- Keep connection failures actionable in the UI and preserve saved shots. Use the in-app browser for visual checks. Run the checks in docs/APP.md appropriate to the changed boundary.
- Before changing BLE motion or settings, consult PROTOCOL.md and the dated hardware evidence it links. Do not infer physical speed or camera angles from raw field widths.

## Agent skills

### Issue tracker

Issues and specs live in GitHub Issues for wareabouts/open-rig. See `docs/agents/issue-tracker.md`.

### Triage labels

Use the five default triage labels. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context layout with root `GLOSSARY.md` and `docs/adr/`, created as needed. See `docs/agents/domain.md`.
