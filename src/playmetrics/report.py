"""HTML summary generation for a completed extraction run."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime
from pathlib import Path

import pandas as pd

from .config import DEFAULT_EXCLUDED_COACHES_FILE

COACH_SECTIONS = {"Head Coach", "Assistant Coach", "Coach (Intending)"}

SECTION_ORDER = [
    "Head Coach", "Assistant Coach", "Referee", "Youth Referee",
    "Fields Support", "Behind the Scenes",
    "Coach (Intending)", "Referee (Intending)", "Other Volunteer Opportunities",
]

POSITION_ALIASES = {
    "Field Prep": "Fields Support",
}

SOURCE_COLORS = {
    "Volunteer Signups": "#1a56db",
    "Volunteers":        "#059669",
    "Coach Requests":    "#d97706",
    "Player Questions":  "#7c3aed",
}

TABLE_SECTIONS = {
    "Head Coach", "Assistant Coach", "Referee", "Youth Referee",
    "Fields Support", "Behind the Scenes",
    "Coach (Intending)", "Referee (Intending)", "Other Volunteer Opportunities",
}

VOL_COL_ROLE_MAP = {
    "volunteer_head_coach":        "Head Coach",
    "volunteer_assistant_coach":   "Assistant Coach",
    "volunteer_referee":           "Referee",
    "volunteer_fields_support":    "Fields Support",
    "volunteer_youth_referee":     "Youth Referee",
    "volunteer_behind_the_scenes": "Behind the Scenes",
}

DIVISION_SECTIONS = {"Head Coach", "Assistant Coach", "Coach (Intending)"}
LICENSE_SECTIONS = {"Referee", "Youth Referee", "Referee (Intending)"}

LABEL_MAP = {
    "volunteer_signups": "Volunteer Signups",
    "volunteers":        "Volunteers",
    "coach_requests":    "Coach Requests",
    "player_questions":  "Player Questions",
    "players":           "Players",
}


def load_excluded_coaches(path: Path = DEFAULT_EXCLUDED_COACHES_FILE) -> set[str]:
    """Read a plain-text, one-name-per-line list of coaches to strike through
    in the report. Blank lines and lines starting with # are ignored."""
    if not path.exists():
        return set()
    names = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        names.add(line.lower())
    return names


def generate_html_summary(run_dir: Path, results: dict, ts: str, console=None,
                           excluded_coaches: set[str] | None = None) -> Path:
    ts_human = datetime.strptime(ts, "%Y%m%d_%H%M%S").strftime("%Y-%m-%d %H:%M:%S")
    if excluded_coaches is None:
        excluded_coaches = load_excluded_coaches()

    dfs: dict[str, pd.DataFrame | None] = {}
    for name, path in results.items():
        if path and path.exists():
            try:
                dfs[name] = pd.read_excel(path)
            except Exception:
                dfs[name] = None
        else:
            dfs[name] = None

    # ── Unique-volunteer cell builders ────────────────────────────────────────

    def _vol_signups_cell(df: pd.DataFrame) -> str:
        unique_vols = df["volunteer_email"].dropna().nunique()
        counts = df.groupby("volunteer_position")["volunteer_email"].nunique().sort_index()
        lines = f'<span class="vol-line"><em>Unique: <strong>{unique_vols}</strong></em></span>'
        for pos, n in counts.items():
            lines += f'<span class="vol-line">{pos}: <strong>{n}</strong></span>'
        return lines

    def _coach_req_cell(df: pd.DataFrame) -> str:
        unique_vols = df["coach_email"].dropna().nunique()
        head = df.loc[df["head_coach"] == True, "coach_email"].dropna().nunique()
        asst = df.loc[df["assistant_coach"] == True, "coach_email"].dropna().nunique()
        return (
            f'<span class="vol-line"><em>Unique: <strong>{unique_vols}</strong></em></span>'
            f'<span class="vol-line">Head Coach: <strong>{head}</strong></span>'
            f'<span class="vol-line">Assistant Coach: <strong>{asst}</strong></span>'
        )

    def _player_q_cell(df: pd.DataFrame) -> str:
        is_coach = df.get("Do you intend to Coach this player?") == "Yes"
        is_ref = df.get("Are you intending to referee?") == "Yes"
        is_other = df.get("Would you like us to contact you with additional volunteer Opportunities?") == "Yes"
        is_any = is_coach | is_ref | is_other
        unique_vols = df.loc[is_any, ["account_first_name", "account_last_name"]].drop_duplicates().shape[0]
        return (
            f'<span class="vol-line"><em>Unique: <strong>{unique_vols}</strong></em></span>'
            f'<span class="vol-line">Coach: <strong>{is_coach.sum()}</strong></span>'
            f'<span class="vol-line">Ref: <strong>{is_ref.sum()}</strong></span>'
            f'<span class="vol-line">Other: <strong>{is_other.sum()}</strong></span>'
        )

    # ── Summary table ─────────────────────────────────────────────────────────

    rows_html = ""
    for name, path in results.items():
        label = LABEL_MAP.get(name, name)
        df = dfs.get(name)
        if df is not None:
            nrows, ncols = df.shape
            file_uri = path.as_uri()
            fname_link = f'<a href="{file_uri}">{path.name}</a>'
            if name in ("volunteer_signups", "volunteers"):
                unique_cell = _vol_signups_cell(df)
            elif name == "coach_requests":
                unique_cell = _coach_req_cell(df)
            elif name == "player_questions":
                unique_cell = _player_q_cell(df)
            else:
                unique_cell = "—"
            status = '<span class="ok">OK</span>'
            rows_html += (
                f"<tr><td>{label}</td><td>{fname_link}</td>"
                f"<td>{nrows}</td><td>{ncols}</td>"
                f"<td>{unique_cell}</td><td>{status}</td></tr>\n"
            )
        elif path:
            rows_html += (
                f"<tr><td>{label}</td><td>{path.name}</td>"
                f"<td>—</td><td>—</td><td>—</td>"
                f'<td><span class="fail">FAILED</span></td></tr>\n'
            )
        else:
            rows_html += (
                f"<tr><td>{label}</td><td>—</td><td>—</td><td>—</td><td>—</td>"
                f'<td><span class="fail">FAILED</span></td></tr>\n'
            )

    # ── Volunteer sections ────────────────────────────────────────────────────

    sections: dict[str, list[tuple]] = defaultdict(list)

    def _phone(val) -> str:
        s = str(val).strip() if pd.notna(val) else ""
        return s if s and s.lower() not in ("nan", "none", "") else "—"

    def _division(row, col="age_group") -> str:
        v = row.get(col)
        return str(v).strip() if pd.notna(v) and str(v).strip() else ""

    def _license(row) -> str:
        v = row.get("What level of referee are you qualified for?")
        return str(v).strip() if pd.notna(v) and str(v).strip() else ""

    last_date_lookup: dict[str, pd.Timestamp] = {}

    def _update_date(email: str, raw) -> None:
        if pd.isna(raw) if not isinstance(raw, str) else not raw.strip():
            return
        try:
            d = pd.to_datetime(raw, utc=True)
            key = email.lower()
            if key not in last_date_lookup or d > last_date_lookup[key]:
                last_date_lookup[key] = d
        except Exception:
            pass

    if (df := dfs.get("volunteer_signups")) is not None:
        for _, row in df.iterrows():
            _update_date(str(row.get("volunteer_email", "")), row.get("date"))

    if (df := dfs.get("volunteers")) is not None:
        for _, row in df.iterrows():
            _update_date(str(row.get("volunteer_email", "")), row.get("registered_on"))

    if (df := dfs.get("coach_requests")) is not None:
        for _, row in df.iterrows():
            _update_date(str(row.get("coach_email", "")), row.get("created_at"))

    if (df := dfs.get("player_questions")) is not None:
        for _, row in df.iterrows():
            _update_date(str(row.get("account_email", "")), row.get("registered_on"))

    def _last_date(email: str) -> str:
        ts_ = last_date_lookup.get(email.lower())
        return ts_.strftime("%m/%d/%y") if ts_ else ""

    ref_license_lookup: dict[str, str] = {}
    if (pq_df := dfs.get("player_questions")) is not None:
        for _, row in pq_df.iterrows():
            lic = _license(row)
            if lic:
                email = str(row.get("account_email", "")).lower()
                if email:
                    ref_license_lookup[email] = lic

    # Coach → division fallback: coaches are often also a player's parent, so
    # when a coach has no division of their own, match their name against the
    # players export's parent columns and borrow that player's age group.
    parent_division_lookup: dict[str, set[str]] = defaultdict(set)
    if (players_df := dfs.get("players")) is not None:
        for _, prow in players_df.iterrows():
            div = _division(prow, "age_group")
            if not div:
                continue
            for fn_col, ln_col in (("parent1_first_name", "parent1_last_name"),
                                    ("parent2_first_name", "parent2_last_name")):
                fn = str(prow.get(fn_col, "")).strip()
                ln = str(prow.get(ln_col, "")).strip()
                if fn and ln and fn.lower() != "nan" and ln.lower() != "nan":
                    parent_division_lookup[f"{fn} {ln}".lower()].add(div)

    def _division_from_players_export(name: str) -> list[str]:
        return sorted(parent_division_lookup.get(name.strip().lower(), ()), key=_sort_div_key)

    if (df := dfs.get("volunteer_signups")) is not None:
        for _, row in df.iterrows():
            name_str = f"{row.get('volunteer_first_name', '')} {row.get('volunteer_last_name', '')}".strip()
            email_str = str(row.get("volunteer_email", "—"))
            phone_str = _phone(row.get("volunteer_mobile_number"))
            pos = POSITION_ALIASES.get(str(row.get("volunteer_position", "Unknown")),
                                        str(row.get("volunteer_position", "Unknown")))
            lic = ref_license_lookup.get(email_str.lower(), "")
            sections[pos].append((name_str, email_str, phone_str, "Volunteer Signups", [], "", lic, _last_date(email_str)))

    if (df := dfs.get("volunteers")) is not None:
        for _, row in df.iterrows():
            name_str = f"{row.get('volunteer_first_name', '')} {row.get('volunteer_last_name', '')}".strip()
            email_str = str(row.get("volunteer_email", "—"))
            phone_str = _phone(row.get("volunteer_mobile_number"))
            pos = POSITION_ALIASES.get(str(row.get("volunteer_position", "Unknown")),
                                        str(row.get("volunteer_position", "Unknown")))
            lic = ref_license_lookup.get(email_str.lower(), "")
            sections[pos].append((name_str, email_str, phone_str, "Volunteers", [], _division(row), lic, _last_date(email_str)))

    if (df := dfs.get("coach_requests")) is not None:
        for _, row in df.iterrows():
            raw_name = row.get("coach_name")
            email_str = str(row.get("coach_email", "—"))
            name_str = str(raw_name) if pd.notna(raw_name) and str(raw_name).strip() else email_str
            phone_str = _phone(row.get("coach_phone"))
            if row.get("head_coach") == True:
                sections["Head Coach"].append((name_str, email_str, phone_str, "Coach Requests", [], "", "", _last_date(email_str)))
            if row.get("assistant_coach") == True:
                sections["Assistant Coach"].append((name_str, email_str, phone_str, "Coach Requests", [], "", "", _last_date(email_str)))

    if (df := dfs.get("player_questions")) is not None:
        for _, row in df.iterrows():
            name_str = f"{row.get('account_first_name', '')} {row.get('account_last_name', '')}".strip()
            email_str = str(row.get("account_email", "—"))
            phone_str = _phone(row.get("account_phone"))
            div = _division(row)
            lic = _license(row)
            dt = _last_date(email_str)
            if row.get("Do you intend to Coach this player?") == "Yes":
                sections["Coach (Intending)"].append((name_str, email_str, phone_str, "Player Questions", [], div, "", dt))
            if row.get("Are you intending to referee?") == "Yes":
                sections["Referee (Intending)"].append((name_str, email_str, phone_str, "Player Questions", [], "", lic, dt))
            if row.get("Would you like us to contact you with additional volunteer Opportunities?") == "Yes":
                roles = [role for col, role in VOL_COL_ROLE_MAP.items() if pd.notna(row.get(col))]
                if row.get("Do you intend to Coach this player?") in ("Yes", "Maybe"):
                    roles.append("Coach (Intending)")
                if row.get("Are you intending to referee?") in ("Yes", "Maybe"):
                    roles.append("Referee (Intending)")
                sections["Other Volunteer Opportunities"].append((name_str, email_str, phone_str, "Player Questions", roles, "", "", dt))

    ordered_keys = SECTION_ORDER + [k for k in sections if k not in SECTION_ORDER]

    def _source_badge(source: str) -> str:
        color = SOURCE_COLORS.get(source, "#6b7280")
        return f'<span class="badge" style="background:{color}">{source}</span>'

    # ── Volunteer summary stats ───────────────────────────────────────────────

    def _sort_div_key(d: str) -> int:
        try:
            return int(d.upper().rstrip("U"))
        except ValueError:
            return 999

    def _dedup_section(sec_key: str) -> list[dict]:
        by_email: dict = {}
        for vname, vemail, vphone, vsource, vroles, vdiv, vlic, vdate in sections.get(sec_key, []):
            key = vemail.lower()
            if key not in by_email:
                by_email[key] = {"divisions": [vdiv] if vdiv else []}
            else:
                if vdiv and vdiv not in by_email[key]["divisions"]:
                    by_email[key]["divisions"].append(vdiv)
        return list(by_email.values())

    def _div_breakdown_html(deduped: list[dict]) -> str:
        counts: dict[str, int] = defaultdict(int)
        for entry in deduped:
            for div in entry["divisions"]:
                if div:
                    counts[div] += 1
        if not counts:
            return ""
        return " ".join(
            f'<span class="div-chip">{d}<span class="div-count">{counts[d]}</span></span>'
            for d in sorted(counts, key=_sort_div_key)
        )

    def _stat_row(label: str, sec_key: str, show_div: bool = False) -> str:
        deduped = _dedup_section(sec_key)
        total = len(deduped)
        breakdown = _div_breakdown_html(deduped) if show_div else ""
        return (
            f"<tr><td>{label}</td><td><strong>{total}</strong></td>"
            f"<td>{breakdown or '—'}</td></tr>\n"
        )

    stat_rows = "".join([
        _stat_row("Referee", "Referee"),
        _stat_row("Youth Referee", "Youth Referee"),
        _stat_row("Head Coach", "Head Coach", show_div=True),
        _stat_row("Assistant Coach", "Assistant Coach", show_div=True),
        _stat_row("Fields Support", "Fields Support"),
        _stat_row("Behind the Scenes", "Behind the Scenes"),
        _stat_row("Coach (Intending)", "Coach (Intending)", show_div=True),
        _stat_row("Referee (Intending)", "Referee (Intending)"),
        _stat_row("Other Volunteer Opportunities", "Other Volunteer Opportunities"),
    ])

    rollup_html = (
        '<table class="vol-table">'
        '<thead><tr><th>Role</th><th>Unique</th><th>Breakdown by Division</th></tr></thead>'
        f'<tbody>{stat_rows}</tbody>'
        '</table>\n'
    )

    sections_html = ""
    for sec_type in ordered_keys:
        vols = sections.get(sec_type)
        if not vols:
            continue
        sorted_vols = sorted(vols, key=lambda x: x[0])
        heading = f'<h2>{sec_type} <span class="sec-count">({len(vols)})</span></h2>\n'

        if sec_type in TABLE_SECTIONS:
            by_email: dict = {}
            for vname, vemail, vphone, vsource, vroles, vdiv, vlic, vdate in sorted_vols:
                key = vemail.lower()
                if key not in by_email:
                    by_email[key] = {"name": vname, "email": vemail, "phone": vphone,
                                      "sources": [vsource], "roles": list(vroles),
                                      "divisions": [vdiv] if vdiv else [],
                                      "license": vlic, "last_date": vdate}
                else:
                    entry = by_email[key]
                    if "@" in entry["name"] and "@" not in vname:
                        entry["name"] = vname
                    if entry["phone"] == "—" and vphone != "—":
                        entry["phone"] = vphone
                    if vsource not in entry["sources"]:
                        entry["sources"].append(vsource)
                    for r in vroles:
                        if r not in entry["roles"]:
                            entry["roles"].append(r)
                    if vdiv and vdiv not in entry["divisions"]:
                        entry["divisions"].append(vdiv)
                    if not entry["license"] and vlic:
                        entry["license"] = vlic
                    if vdate and vdate > entry["last_date"]:
                        entry["last_date"] = vdate
            deduped = sorted(by_email.values(), key=lambda x: x["name"])

            if sec_type == "Head Coach":
                for v in deduped:
                    if not v["divisions"] and "@" not in v["name"]:
                        v["divisions"] = _division_from_players_export(v["name"])

            show_roles = any(v["roles"] for v in deduped)
            show_div = sec_type in DIVISION_SECTIONS and any(v["divisions"] for v in deduped)
            show_lic = sec_type in LICENSE_SECTIONS and any(v["license"] for v in deduped)

            th = '<tr><th class="sortable">Name</th><th class="sortable">Email</th><th>Phone</th>'
            th += '<th class="sortable">Division</th>' if show_div else ""
            th += '<th class="sortable">Ref License</th>' if show_lic else ""
            th += '<th class="sortable">Last Date</th>'
            th += "<th>Source</th>"
            th += '<th class="sortable">Preferred Roles</th>' if show_roles else ""
            th += "</tr>"
            header = f"<thead>{th}</thead>"

            row_parts = []
            for v in deduped:
                is_excluded = sec_type in COACH_SECTIONS and v["name"].strip().lower() in excluded_coaches
                row_class = ' class="excluded-coach"' if is_excluded else ""
                name_cell = v['name']
                if is_excluded:
                    name_cell += ' <span class="excluded-tag">(No longer available)</span>'
                td = f"<tr{row_class}><td>{name_cell}</td><td>{v['email']}</td><td>{v['phone']}</td>"
                td += f"<td>{', '.join(sorted(v['divisions'])) or '—'}</td>" if show_div else ""
                td += f"<td>{v['license'] or '—'}</td>" if show_lic else ""
                td += f"<td>{v['last_date'] or '—'}</td>"
                td += f"<td>{''.join(_source_badge(s) for s in v['sources'])}</td>"
                td += f"<td>{', '.join(v['roles']) if v['roles'] else '—'}</td>" if show_roles else ""
                td += "</tr>\n"
                row_parts.append(td)
            rows = "".join(row_parts)
            body = f'<table class="vol-table">{header}<tbody>{rows}</tbody></table>\n'
        else:
            items = "".join(
                f"<li>{vname} {_source_badge(vsource)}</li>\n"
                for vname, _, __, vsource, _roles, _div, _lic, _dt in sorted_vols
            )
            body = f'<ul class="vol-list">{items}</ul>\n'
        sections_html += heading + body

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Playmetrics Export — {ts_human}</title>
  <style>
    body {{ font-family: system-ui, sans-serif; max-width: 960px; margin: 2rem auto; color: #111; }}
    h1 {{ color: #1a56db; margin-bottom: 0.25rem; }}
    h2 {{ color: #1e3a8a; margin: 2rem 0 0.5rem; border-bottom: 2px solid #e5e7eb; padding-bottom: 4px; }}
    p {{ margin: 0.3rem 0; color: #555; }}
    table {{ width: 100%; border-collapse: collapse; margin-top: 1.5rem; }}
    th {{ background: #1a56db; color: #fff; padding: 9px 14px; text-align: left; }}
    td {{ padding: 8px 14px; border-bottom: 1px solid #e5e7eb; vertical-align: top; }}
    tr:last-child td {{ border-bottom: none; }}
    tr:hover td {{ background: #f0f4ff; }}
    a {{ color: #1a56db; text-decoration: none; font-size: 0.88em; }}
    a:hover {{ text-decoration: underline; }}
    .ok   {{ color: #059669; font-weight: 600; }}
    .fail {{ color: #dc2626; font-weight: 600; }}
    .vol-line {{ display: block; font-size: 0.85em; color: #444; }}
    .sec-count {{ font-size: 0.75em; font-weight: 400; color: #6b7280; }}
    .vol-list {{ list-style: none; padding: 0; margin: 0; columns: 2; column-gap: 2rem; }}
    .vol-list li {{ padding: 4px 0; border-bottom: 1px solid #f3f4f6; break-inside: avoid; }}
    .badge {{ display: inline-block; font-size: 0.72em; color: #fff; border-radius: 4px;
              padding: 1px 6px; margin-left: 6px; vertical-align: middle; white-space: nowrap; }}
    .vol-table {{ width: 100%; border-collapse: collapse; margin-top: 0.5rem; font-size: 0.9em; }}
    .vol-table th {{ background: #1e3a8a; color: #fff; padding: 7px 12px; text-align: left; }}
    .vol-table td {{ padding: 6px 12px; border-bottom: 1px solid #e5e7eb; }}
    .vol-table tr:last-child td {{ border-bottom: none; }}
    .vol-table tr:hover td {{ background: #f0f4ff; }}
    .div-chip {{ display: inline-flex; align-items: center; gap: 4px; background: #eff6ff;
                 border: 1px solid #bfdbfe; border-radius: 6px; padding: 2px 7px;
                 font-size: 0.82em; color: #1e40af; margin: 2px 1px; white-space: nowrap; }}
    .div-count {{ background: #1e40af; color: #fff; border-radius: 10px;
                  padding: 0 5px; font-size: 0.85em; font-weight: 600; }}
    .vol-table th.sortable {{ cursor: pointer; user-select: none; }}
    .vol-table th.sortable:hover {{ background: #1e40af; }}
    .vol-table th.sortable::after {{ content: " ⇅"; opacity: 0.5; font-size: 0.8em; }}
    .vol-table th.sort-asc::after {{ content: " ▲"; opacity: 1; }}
    .vol-table th.sort-desc::after {{ content: " ▼"; opacity: 1; }}
    tr.excluded-coach td {{ text-decoration: line-through; color: #9ca3af; }}
    .excluded-tag {{ text-decoration: none; font-size: 0.8em; color: #dc2626; font-weight: 600; }}
  </style>
</head>
<body>
  <h1>Playmetrics Export Summary</h1>
  <p>Run: <strong>{ts_human}</strong></p>
  <p>Directory: <code>{run_dir}</code></p>

  <table>
    <thead>
      <tr><th>Dataset</th><th>File</th><th>Rows</th><th>Columns</th><th>Unique Volunteers</th><th>Status</th></tr>
    </thead>
    <tbody>
      {rows_html}
    </tbody>
  </table>

  <hr style="margin-top:3rem; border:none; border-top:2px solid #e5e7eb;">
  <h1 style="margin-top:2rem;">Volunteer Summary</h1>
  {rollup_html}

  <hr style="margin-top:3rem; border:none; border-top:2px solid #e5e7eb;">
  <h1 style="margin-top:2rem;">Volunteers by Type</h1>
  {sections_html}
<script>
  document.querySelectorAll('.vol-table').forEach(table => {{
    const headers = table.querySelectorAll('th.sortable');
    headers.forEach((th, colIdx) => {{
      th.addEventListener('click', () => {{
        const asc = !th.classList.contains('sort-asc');
        table.querySelectorAll('th').forEach(h => h.classList.remove('sort-asc','sort-desc'));
        th.classList.add(asc ? 'sort-asc' : 'sort-desc');

        const allTh = Array.from(table.querySelectorAll('thead th'));
        const col   = allTh.indexOf(th);

        const tbody = table.querySelector('tbody');
        const rows  = Array.from(tbody.querySelectorAll('tr'));
        const label   = th.textContent.trim();
        const isDate  = label.startsWith('Last Date');
        const isDiv   = label === 'Division';

        rows.sort((a, b) => {{
          const av = a.cells[col]?.textContent.trim() ?? '';
          const bv = b.cells[col]?.textContent.trim() ?? '';
          if (isDate) {{
            const da = av ? new Date(av) : new Date(0);
            const db = bv ? new Date(bv) : new Date(0);
            return asc ? da - db : db - da;
          }}
          if (isDiv) {{
            const na = parseInt(av) || 999;
            const nb = parseInt(bv) || 999;
            return asc ? na - nb : nb - na;
          }}
          return asc ? av.localeCompare(bv) : bv.localeCompare(av);
        }});
        rows.forEach(r => tbody.appendChild(r));
      }});
    }});
  }});
</script>
</body>
</html>
"""
    out = run_dir / "Volunteer-Summary.html"
    out.write_text(html, encoding="utf-8")
    if console:
        console.log(f"[html summary] {out}")
    return out


def generate_missing_player_questions_report(run_dir: Path, results: dict, console=None) -> Path | None:
    """
    Players present in the players export whose player_id has no matching
    row in the player_questions export (i.e. no registration-question
    response on file for that player).
    """
    players_path = results.get("players")
    pq_path = results.get("player_questions")
    if not players_path or not players_path.exists() or not pq_path or not pq_path.exists():
        if console:
            console.log("[yellow]Skipping missing-player-questions report "
                         "(players and/or player_questions export unavailable).[/yellow]")
        return None

    players_df = pd.read_excel(players_path)
    pq_df = pd.read_excel(pq_path)

    answered_ids = set(pq_df["player_id"].dropna().astype("int64"))
    missing = players_df[~players_df["id"].astype("int64").isin(answered_ids)].copy()
    missing = missing.sort_values(["player_last_name", "player_first_name"])

    def _cell(v) -> str:
        return str(v).strip() if pd.notna(v) and str(v).strip() else "—"

    rows_html = ""
    for _, row in missing.iterrows():
        name = f"{row.get('player_first_name', '')} {row.get('player_last_name', '')}".strip()
        emails = [str(e).strip() for e in (row.get("parent1_email"), row.get("parent2_email"))
                  if pd.notna(e) and str(e).strip()]
        email_html = "<br>".join(emails) if emails else "—"
        rows_html += (
            f"<tr><td>{name}</td><td>{_cell(row.get('age_group'))}</td>"
            f"<td>{_cell(row.get('team'))}</td><td>{email_html}</td></tr>\n"
        )

    ts_human = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Players Missing Registration Questions</title>
  <style>
    body {{ font-family: system-ui, sans-serif; max-width: 960px; margin: 2rem auto; color: #111; }}
    h1 {{ color: #1a56db; margin-bottom: 0.25rem; }}
    p {{ margin: 0.3rem 0; color: #555; }}
    table {{ width: 100%; border-collapse: collapse; margin-top: 1.5rem; font-size: 0.9em; }}
    th {{ background: #1e3a8a; color: #fff; padding: 9px 14px; text-align: left; }}
    td {{ padding: 8px 14px; border-bottom: 1px solid #e5e7eb; vertical-align: top; }}
    tr:last-child td {{ border-bottom: none; }}
    tr:hover td {{ background: #f0f4ff; }}
    th.sortable {{ cursor: pointer; user-select: none; }}
    th.sortable:hover {{ background: #1a56db; }}
    th.sortable::after {{ content: " ⇅"; opacity: 0.5; font-size: 0.8em; }}
    th.sort-asc::after {{ content: " ▲"; opacity: 1; }}
    th.sort-desc::after {{ content: " ▼"; opacity: 1; }}
  </style>
</head>
<body>
  <h1>Players Missing Registration Questions</h1>
  <p>Run: <strong>{ts_human}</strong></p>
  <p>Directory: <code>{run_dir}</code></p>
  <p><strong>{len(missing)}</strong> of <strong>{len(players_df)}</strong> players in the Players
     export have no matching response in the Player Questions export.</p>

  <table>
    <thead>
      <tr><th class="sortable">Player</th><th class="sortable">Age Group</th>
          <th class="sortable">Team</th><th>Email</th></tr>
    </thead>
    <tbody>
      {rows_html}
    </tbody>
  </table>
<script>
  document.querySelectorAll('table').forEach(table => {{
    const headers = table.querySelectorAll('th.sortable');
    headers.forEach(th => {{
      th.addEventListener('click', () => {{
        const asc = !th.classList.contains('sort-asc');
        table.querySelectorAll('th').forEach(h => h.classList.remove('sort-asc','sort-desc'));
        th.classList.add(asc ? 'sort-asc' : 'sort-desc');

        const allTh = Array.from(table.querySelectorAll('thead th'));
        const col = allTh.indexOf(th);
        const tbody = table.querySelector('tbody');
        const rows = Array.from(tbody.querySelectorAll('tr'));

        rows.sort((a, b) => {{
          const av = a.cells[col]?.textContent.trim() ?? '';
          const bv = b.cells[col]?.textContent.trim() ?? '';
          return asc ? av.localeCompare(bv) : bv.localeCompare(av);
        }});
        rows.forEach(r => tbody.appendChild(r));
      }});
    }});
  }});
</script>
</body>
</html>
"""
    out = run_dir / "Missing-Player-Questions.html"
    out.write_text(html, encoding="utf-8")
    if console:
        console.log(f"[html report] {out}  ({len(missing)} players missing)")
    return out
