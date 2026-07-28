# playmetrics

CLI that extracts AYSO Region 45 volunteer/coaching data from Playmetrics
(volunteer signups, volunteer info, coach requests, player question
responses) and writes a sortable HTML summary.

## Setup

```bash
python3 -m venv .venv
.venv/bin/pip install -e .
cp .env.example .env   # fill in PLAYMETRICS_EMAIL / PLAYMETRICS_PASSWORD
```

First run needs a headed browser to complete 2FA; the session is then saved
to `.session.json` and reused on subsequent runs.

## Usage

```bash
.venv/bin/playmetrics                       # extract all four datasets
.venv/bin/playmetrics --dataset coach-requests  # just one (repeatable)
.venv/bin/playmetrics --headless             # after the session is saved
.venv/bin/playmetrics --output-dir ~/exports
```

Output goes to a timestamped `<output-dir>/playmetrics_<YYYYMMDD_HHMMSS>/`
directory containing four `.xlsx` files and `Volunteer-Summary.html`.
