"""
Commission Payout Checker - Step 4: Demo Report
-----------------------------------------------
Builds a one-page HTML report from the files the other scripts wrote, so
anyone can see the results in a browser - no Python needed to view it.

Run it last:
    python3 build_report.py

Writes:
    output/report.html   open it in any browser (double-click in Finder)
    docs/index.html      the same page, ready for GitHub Pages hosting

Uses only the Python standard library - nothing to install.
"""

import csv
import html
import os
import re
import shutil
from datetime import date

DATA_DIR, OUT_DIR, DOCS_DIR = "data", "output", "docs"


def read_csv(folder, name, required=True):
    path = os.path.join(folder, name)
    if not os.path.exists(path):
        if required:
            raise SystemExit(f"Missing {path}. Run generate_data.py and payout_calc.py first.")
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def money(x):
    x = float(x or 0)
    return f"-${abs(x):,.0f}" if x < 0 else f"${x:,.0f}"


def esc(s):
    return html.escape(str(s or ""))


def inline_md(text):
    """Bold and `code` inside one line of markdown."""
    t = esc(text)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"`(.+?)`", r"<code>\1</code>", t)
    return t


def md_to_html(md):
    """Small markdown converter: headings, tables, bullets, paragraphs."""
    out, lines, i = [], md.splitlines(), 0
    while i < len(lines):
        line = lines[i].strip()
        if not line:
            i += 1
        elif line.startswith("#"):
            level = min(len(line) - len(line.lstrip("#")) + 1, 4)
            out.append(f"<h{level}>{inline_md(line.lstrip('#').strip())}</h{level}>")
            i += 1
        elif line.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
                    rows.append(cells)
                i += 1
            if rows:
                head = "".join(f"<th>{inline_md(c)}</th>" for c in rows[0])
                body = "".join("<tr>" + "".join(f"<td>{inline_md(c)}</td>" for c in r) + "</tr>"
                               for r in rows[1:])
                out.append(f'<div class="scroll"><table><thead><tr>{head}</tr></thead>'
                           f"<tbody>{body}</tbody></table></div>")
        elif line[:2] in ("- ", "* "):
            items = []
            while i < len(lines) and lines[i].strip()[:2] in ("- ", "* "):
                items.append(f"<li>{inline_md(lines[i].strip()[2:])}</li>")
                i += 1
            out.append("<ul>" + "".join(items) + "</ul>")
        else:
            out.append(f"<p>{inline_md(line)}</p>")
            i += 1
    return "\n".join(out)


# ---------------------------------------------------------------------------
# Load results
# ---------------------------------------------------------------------------
payouts = read_csv(OUT_DIR, "payouts.csv")
exceptions = read_csv(OUT_DIR, "exceptions.csv")
corrections = {r["rep_id"]: r for r in read_csv(OUT_DIR, "corrections.csv")}
ai = {r["rep_id"]: r for r in read_csv(OUT_DIR, "ai_review.csv", required=False)}
planted = read_csv(DATA_DIR, "planted_issues.csv", required=False)
plan_review_path = os.path.join(OUT_DIR, "plan_review.md")
plan_review = ""
if os.path.exists(plan_review_path):
    with open(plan_review_path, encoding="utf-8") as f:
        plan_review = re.sub(r"^# .*\n", "", f.read(), count=1)   # drop its title

total_payout = sum(float(r["annual_payout"]) for r in payouts)
flagged = sorted({e["rep_id"] for e in exceptions})
overpay = -sum(min(0, float(c["change"])) for c in corrections.values())
rep_names = {r["rep_id"]: r for r in payouts}

# Scorecard against the planted problems (same rule as payout_calc.py)
flagged_deals = {e["deal_id"] for e in exceptions if e["deal_id"]}
caught = 0
for p in planted:
    ids = [x for x in p["deal_id"].split(";") if x]
    caught += any(i in flagged_deals for i in ids) if ids else p["rep_id"] in flagged

# ---------------------------------------------------------------------------
# Review queue rows: errors first, biggest dollar impact first
# ---------------------------------------------------------------------------
BADGE = {"Setup error": ("critical", "&#9888;"),          # warning sign
         "Crediting error": ("serious", "&#9888;"),
         "Payout rule applied": ("info", "&#9432;"),       # circled i
         "Legitimate - verify": ("neutral", "&#10003;")}   # check mark
ORDER = list(BADGE)


def category(rep_id):
    if rep_id in ai and ai[rep_id].get("category"):
        return ai[rep_id]["category"]
    return "Needs review" if corrections[rep_id]["fix_in_source_system"] == "Yes" \
        else "Legitimate - verify"


rows = []
for rep_id in flagged:
    c, a, p = corrections[rep_id], ai.get(rep_id, {}), rep_names[rep_id]
    cat = category(rep_id)
    kind, icon = BADGE.get(cat, ("neutral", "&#8226;"))
    checks = sorted({e["check"] for e in exceptions if e["rep_id"] == rep_id})
    n_flags = sum(1 for e in exceptions if e["rep_id"] == rep_id)
    detail = []
    if a.get("evidence"):
        detail.append(f"<p><b>Evidence:</b> {esc(a['evidence'])}</p>")
    detail.append(f"<p><b>Checks that fired:</b> {esc(', '.join(checks))}</p>")
    detail.append(f"<p><b>Proposed fixes (make in the source system):</b> "
                  f"{esc(c['proposed_fixes'])}</p>")
    if a.get("recommended_action"):
        detail.append(f"<p><b>Recommended action:</b> {esc(a['recommended_action'])}</p>")
    if a.get("rep_message"):
        detail.append(f"<p><b>Draft note to rep:</b> <i>{esc(a['rep_message'])}</i></p>")
    change = float(c["change"])
    rows.append((ORDER.index(cat) if cat in ORDER else 1, change, f"""
<tr>
  <td><b>{esc(rep_id)}</b><br><span class="muted">{esc(p['rep_name'])} &middot; {esc(p['role'])}</span></td>
  <td><span class="badge {kind}"><span aria-hidden="true">{icon}</span> {esc(cat)}</span></td>
  <td class="num">{n_flags}</td>
  <td class="num">{money(c['current_payout'])}</td>
  <td class="num">{money(c['proposed_corrected_payout'])}</td>
  <td class="num {'neg' if change < 0 else ''}">{money(change) if change else '&mdash;'}</td>
  <td><details><summary>{esc(a.get('likely_cause') or c['proposed_fixes'])}</summary>
      {''.join(detail)}</details></td>
</tr>"""))
rows.sort(key=lambda r: (r[0], r[1]))
review_rows = "".join(r[2] for r in rows)

ai_note = ("Explanations written by Gemini; every dollar figure is calculated by code."
           if ai else "AI explanations not run yet - run ai_explain.py to add them.")
score = f"{caught} of {len(planted)}" if planted else "n/a"
plan_html = md_to_html(plan_review) if plan_review else \
    "<p class='muted'>Run ai_explain.py to add the plan document review.</p>"

page = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Commission Payout Checker - Demo</title>
<style>
  :root {{
    color-scheme: light;
    --surface: #ffffff; --surface-2: #f6f6f4; --line: #e3e3df;
    --text: #191919; --text-2: #666666; --accent: #257de0;
    --critical: #dc3c3d; --serious: #f18a59; --info: #257de0; --good: #0aac23;
  }}
  @media (prefers-color-scheme: dark) {{
    :root {{ color-scheme: dark; --surface: #191919; --surface-2: #232323;
            --line: #353535; --text: #efefef; --text-2: #9c9c9c; --accent: #338ced;
            --info: #338ced; }}
  }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; background: var(--surface); color: var(--text);
         font: 15px/1.5 -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }}
  main {{ max-width: 1120px; margin: 0 auto; padding: 40px 24px 64px; }}
  h1 {{ font-size: 28px; margin: 0 0 4px; letter-spacing: -0.01em; }}
  h2 {{ font-size: 19px; margin: 44px 0 6px; }}
  h3, h4 {{ font-size: 15px; margin: 20px 0 6px; }}
  p {{ margin: 6px 0; }}
  .muted {{ color: var(--text-2); }}
  .lead {{ color: var(--text-2); max-width: 760px; }}
  .tag {{ display: inline-block; font-size: 12px; padding: 2px 8px; border-radius: 999px;
         border: 1px solid var(--line); color: var(--text-2); margin-left: 8px;
         vertical-align: middle; }}
  .tiles {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
           gap: 12px; margin-top: 28px; }}
  .tile {{ background: var(--surface-2); border-radius: 12px; padding: 16px 18px; }}
  .tile .label {{ font-size: 13px; color: var(--text-2); }}
  .tile .value {{ font-size: 28px; font-weight: 600; margin-top: 2px;
                 font-variant-numeric: tabular-nums; }}
  .tile .sub {{ font-size: 12px; color: var(--text-2); }}
  ol.steps {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
             gap: 12px; padding: 0; margin: 12px 0 0; list-style: none; counter-reset: s; }}
  ol.steps li {{ border: 1px solid var(--line); border-radius: 12px; padding: 14px 16px;
                counter-increment: s; }}
  ol.steps li::before {{ content: counter(s); display: inline-block; width: 22px; height: 22px;
                        border-radius: 50%; background: var(--accent); color: #fff;
                        font-size: 12px; text-align: center; line-height: 22px;
                        margin-right: 8px; font-weight: 600; }}
  ol.steps b {{ font-size: 14px; }}
  ol.steps p {{ font-size: 13px; color: var(--text-2); margin-top: 6px; }}
  .scroll {{ overflow-x: auto; margin-top: 12px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 14px; }}
  th {{ text-align: left; font-size: 12px; font-weight: 600; color: var(--text-2);
       border-bottom: 1px solid var(--line); padding: 8px 10px; white-space: nowrap; }}
  td {{ border-bottom: 1px solid var(--line); padding: 10px; vertical-align: top; }}
  td.num, th.num {{ text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }}
  td.neg {{ font-weight: 600; }}
  td:first-child {{ min-width: 130px; }}
  td:last-child {{ min-width: 280px; }}
  @media (max-width: 600px) {{ .tile .value {{ font-size: 22px; }} h1 {{ font-size: 24px; }} }}
  details summary {{ cursor: pointer; }}
  details[open] summary {{ margin-bottom: 6px; }}
  details p {{ font-size: 13px; }}
  .badge {{ display: inline-flex; gap: 5px; align-items: center; white-space: nowrap;
           font-size: 12px; font-weight: 600; padding: 3px 9px; border-radius: 999px;
           border: 1.5px solid var(--line); }}
  .badge.critical {{ border-color: var(--critical); }}
  .badge.critical span {{ color: var(--critical); }}
  .badge.serious {{ border-color: var(--serious); }}
  .badge.serious span {{ color: var(--serious); }}
  .badge.info {{ border-color: var(--info); }}
  .badge.info span {{ color: var(--info); }}
  .badge.neutral span {{ color: var(--good); }}
  code {{ font-size: 12px; background: var(--surface-2); padding: 1px 5px; border-radius: 4px; }}
  footer {{ margin-top: 56px; font-size: 13px; color: var(--text-2);
           border-top: 1px solid var(--line); padding-top: 16px; }}
</style>
</head>
<body>
<main>
  <h1>Commission Payout Checker <span class="tag">Demo &middot; fake data</span></h1>
  <p class="lead">Calculates incentive payouts, flags setup and crediting errors before
  payroll, shows what each payout would be once the error is fixed in the source system,
  and uses AI to explain each exception. Built by Barton Taylor. Report run {date.today():%B %-d, %Y}.</p>

  <div class="tiles">
    <div class="tile"><div class="label">Reps calculated</div>
      <div class="value">{len(payouts)}</div><div class="sub">3 plans: AE, ISM, CSM</div></div>
    <div class="tile"><div class="label">Total calculated payout</div>
      <div class="value">{money(total_payout)}</div><div class="sub">before review</div></div>
    <div class="tile"><div class="label">Reps flagged for review</div>
      <div class="value">{len(flagged)}</div><div class="sub">{len(exceptions)} flags raised</div></div>
    <div class="tile"><div class="label">Overpayment caught</div>
      <div class="value">{money(overpay)}</div><div class="sub">if paid without review</div></div>
    <div class="tile"><div class="label">Planted problems caught</div>
      <div class="value">{score}</div><div class="sub">test answer key</div></div>
  </div>

  <h2>How it works</h2>
  <ol class="steps">
    <li><b>Calculate</b><p>Payout for every deal: base rate, two accelerator gates,
      cap and threshold, all set per plan.</p></li>
    <li><b>Check</b><p>Guardrails (month over 25% of target, payout over 200%, deal over
      26%) and data checks (territory, deal type, termination, duplicates).</p></li>
    <li><b>What-if</b><p>Code recalculates each flagged payout as if the error were fixed.
      Nothing is changed: fixes go back to the source system.</p></li>
    <li><b>Explain</b><p>AI sorts each exception, explains the likely cause, and drafts a
      note to the rep. It never does the payout math.</p></li>
  </ol>

  <h2>Review queue</h2>
  <p class="muted">{ai_note} Click a row's cause to see the evidence, the proposed fix,
  and the draft note to the rep.</p>
  <div class="scroll"><table>
    <thead><tr><th>Rep</th><th>Category</th><th class="num">Flags</th>
      <th class="num">Calculated payout</th><th class="num">Payout if fixed</th>
      <th class="num">Change</th><th>Likely cause</th></tr></thead>
    <tbody>{review_rows}</tbody>
  </table></div>

  <h2>Plan document vs. plan settings</h2>
  <p class="muted">AI comparison of the plan language reps sign with the settings the
  calculator uses.</p>
  {plan_html}

  <footer>All names, deals and payouts are fabricated for demonstration. In production, the
  calculation would run in the company's commissions system of record and the AI layer on an
  approved enterprise AI platform. Python standard library only; AI by Google Gemini.</footer>
</main>
</body>
</html>
"""

os.makedirs(OUT_DIR, exist_ok=True)
os.makedirs(DOCS_DIR, exist_ok=True)
report = os.path.join(OUT_DIR, "report.html")
with open(report, "w", encoding="utf-8") as f:
    f.write(page)
shutil.copyfile(report, os.path.join(DOCS_DIR, "index.html"))
print(f"Wrote {report} and docs/index.html. Open the report in your browser:\n"
      f"    open {report}")
