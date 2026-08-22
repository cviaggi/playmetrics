# playmetrics

CLI that extracts AYSO Region 45 volunteer/coaching data from Playmetrics
(volunteer signups, volunteer info, coach requests, player question
responses, and the full player roster) and writes sortable HTML reports.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
cp .env.example .env   # fill in PLAYMETRICS_EMAIL / PLAYMETRICS_PASSWORD
```

`pip install -e .` registers the `playmetrics` command (via the
`[project.scripts]` entry in `pyproject.toml`) inside this venv, so once it's
activated you can just run `playmetrics` — no path prefix needed.

First run needs a headed browser to complete 2FA; the session is then saved
to `.session.json` and reused on subsequent runs.

## Usage

With the venv activated (`source .venv/bin/activate`):

```bash
playmetrics                              # extract all five datasets
playmetrics --dataset coach-requests     # just one (repeatable)
playmetrics --dataset players
playmetrics --headless                  # after the session is saved
playmetrics --output-dir ~/exports
```

(Or, without activating, run `.venv/bin/playmetrics` directly.)

Output goes to a timestamped `<output-dir>/playmetrics_<YYYYMMDD_HHMMSS>/`
directory containing five `.xlsx` files and two HTML reports.

## Datasets

| `--dataset` value | Source |
|---|---|
| `volunteer-signups` | Volunteers → Signups → 2026/Fall Core campaign export (async) |
| `volunteers` | Programs → 2026/Fall Core → Export Volunteer Info |
| `coach-requests` | Leagues → 2026/Fall Core → Coaching Requests tab (captured from the page's own API response, no export button) |
| `player-questions` | Programs → 2026/Fall Core → Export Responses (registration-question answers) |
| `players` | Players → All Players → More Actions → Export Players (async, full roster) |

## Reports

- **`Volunteer-Summary.html`** — one row per dataset with row/column counts,
  plus a deduplicated, sortable table per volunteer role (Head Coach,
  Assistant Coach, Referee, etc.) merged across all datasets by email. If a
  Head Coach has no division on file, it's inferred by matching their name
  against a player's parent1/parent2 name in the `players` export.
- **`Missing-Player-Questions.html`** — every player in the `players` export
  with no matching response in the `player-questions` export (joined on
  player ID), so you can see who still needs to complete registration
  questions.

## Excluding coaches

`excluded_coaches.txt` (repo root) lists coaches, one full name per line
(case-insensitive; `#` lines are comments), who should be shown as no longer
available. Any matching name in the Head Coach, Assistant Coach, or Coach
(Intending) sections of `Volunteer-Summary.html` is struck through and
tagged "(No longer available)" instead of being removed from the report.
Just add/remove names in that file — no flag needed. Use
`--excluded-coaches-file` to point at a different file if needed.
