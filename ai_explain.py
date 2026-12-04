"""
Commission Payout Checker - Step 3: AI Explanations (Gemini)
------------------------------------------------------------
Reads the flags and corrected payouts from payout_calc.py and asks Gemini,
for each flagged rep:
  - what most likely caused the flag (setup error, crediting error, or a
    legitimate result that just needs a check)
  - what the comp team should do about it
  - a short, plain-English note the analyst could send to the rep
Then it compares plan_document.md (the plan language reps sign) with
plans.csv (what the calculator actually uses) and lists any conflicts.

Before running:
  1. Run generate_data.py and payout_calc.py first.
  2. Your Gemini key must be in the GEMINI_API_KEY environment variable.
     The key is never stored in this file.

Run it from a terminal in this folder:
    python3 ai_explain.py              all flagged reps + plan review
    python3 ai_explain.py R004         one rep only (quick test)
    python3 ai_explain.py --dry-run    show what would be sent, no API call
    python3 ai_explain.py --fresh      ignore saved answers, ask about everyone
    python3 ai_explain.py --test       list usable models and test each one

Writes into the "output" folder:
    ai_review.csv     one row per flagged rep with the AI's assessment
    ai_review.md      the same, as a readable report
    plan_review.md    conflicts between the plan document and plans.csv
    ai_cache.json     saved answers, so reruns skip reps already answered

Uses only the Python standard library - nothing to install.
Free-tier note: Google may use free-tier prompts to improve its products.
That's fine here because all data is fake. Never send real comp data
to a free AI tier.
"""

import csv
import hashlib
import json
import os
import statistics
import sys
import time
import urllib.error
import urllib.request
from collections import defaultdict

# Models to try, in order. Free-tier limits are counted per model, so when
# one is busy or out of quota the script moves to the next. Run --test to
# see which models your key can use.
MODELS = ["gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-flash-lite-latest",
          "gemini-3.1-flash-lite", "gemini-3.5-flash"]
REPS_PER_CALL = 5          # reps reviewed in one request (fewer calls = less quota)
PAUSE_SECONDS = 4          # wait between calls to stay inside per-minute limits
TIMEOUT_SECONDS = 90       # how long to wait for one answer
DATA_DIR, OUT_DIR = "data", "output"

ARGS = sys.argv[1:]
DRY_RUN = "--dry-run" in ARGS
FRESH = "--fresh" in ARGS
TEST = "--test" in ARGS
ONLY_REP = next((a.upper() for a in ARGS if not a.startswith("--")), None)


def read_csv(folder, name):
    with open(os.path.join(folder, name), newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


# ---------------------------------------------------------------------------
# 1. Calling Gemini
# ---------------------------------------------------------------------------
API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
used_model = None          # the model that answered most recently
dead_models = set()        # models out of quota or unavailable this run


def call_model(model, prompt, want_json):
    """One request to one model. Returns text, or raises with the reason."""
    url = ("https://generativelanguage.googleapis.com/v1beta/models/"
           f"{model}:generateContent")
    body = {"contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.2}}
    if want_json:
        body["generationConfig"]["responseMimeType"] = "application/json"
    req = urllib.request.Request(
        url, data=json.dumps(body).encode("utf-8"), method="POST",
        headers={"Content-Type": "application/json", "x-goog-api-key": API_KEY})
    with urllib.request.urlopen(req, timeout=TIMEOUT_SECONDS) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data["candidates"][0]["content"]["parts"][0]["text"]


def ask_gemini(prompt, want_json=True):
    """Try each model until one answers. Busy models get one short retry;
    models that are out of quota or unavailable are skipped for the run."""
    global used_model
    order = ([used_model] if used_model else []) + \
            [m for m in MODELS if m != used_model]
    errors = []
    for model in order:
        if model in dead_models:
            continue
        for attempt in range(2):
            try:
                text = call_model(model, prompt, want_json)
                used_model = model
                return text
            except urllib.error.HTTPError as e:
                detail = e.read().decode("utf-8", "ignore")
                if e.code in (400, 403) and "API key" in detail:
                    sys.exit("Gemini rejected the API key. Check GEMINI_API_KEY.")
                if e.code == 429 and "quota" in detail.lower() and attempt == 1:
                    print(f"    {model}: out of free quota, trying the next model")
                    dead_models.add(model)
                    break
                if e.code in (429, 500, 503) and attempt == 0:
                    reason = "rate limited" if e.code == 429 else "busy"
                    print(f"    {model}: {reason} (HTTP {e.code}), waiting 20s...")
                    time.sleep(20)
                    continue
                print(f"    {model}: HTTP {e.code}, trying the next model")
                if e.code in (404, 429):
                    dead_models.add(model)
                errors.append(f"{model}: HTTP {e.code}")
                break
            except urllib.error.URLError as e:
                if "CERTIFICATE" in str(e.reason).upper():
                    sys.exit("SSL certificate error. On a Mac, run 'Install "
                             "Certificates.command' in Applications > Python 3.x.")
                errors.append(f"{model}: network error {e.reason}")
                break
            except (TimeoutError, OSError):
                print(f"    {model}: no answer after {TIMEOUT_SECONDS}s, trying the next model")
                errors.append(f"{model}: timed out")
                break
    raise RuntimeError("No model answered (" + "; ".join(errors[-3:]) + "). "
                       "The free tier may be busy or out of quota - try later.")


if not API_KEY and not DRY_RUN:
    sys.exit("GEMINI_API_KEY isn't set. Follow the key setup steps, then "
             "open a new terminal and try again. (Or use --dry-run.)")

# ---------------------------------------------------------------------------
# 2. --test: which models can this key use, and which answer right now?
# ---------------------------------------------------------------------------
if TEST:
    try:
        req = urllib.request.Request(
            "https://generativelanguage.googleapis.com/v1beta/models?pageSize=200",
            headers={"x-goog-api-key": API_KEY})
        with urllib.request.urlopen(req, timeout=30) as resp:
            listed = json.loads(resp.read().decode("utf-8")).get("models", [])
        usable = {m["name"].split("/")[-1] for m in listed
                  if "generateContent" in m.get("supportedGenerationMethods", [])}
        missing = [m for m in MODELS if m not in usable]
        print(f"Your key can use {len(usable)} models.")
        if missing:
            print(f"Not available to your key (remove from MODELS): {', '.join(missing)}")
    except Exception as e:
        print(f"Couldn't list models: {str(e)[:150]}")
    print("\nOne quick request to each model in MODELS:")
    for model in MODELS:
        start = time.time()
        try:
            reply = call_model(model, "Reply with the single word OK.", False)
            print(f"  OK    {model:<26} {time.time() - start:5.1f}s")
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", "ignore").lower()
            why = ("out of free quota" if e.code == 429 and "quota" in detail else
                   "busy, try later" if e.code in (500, 503) else
                   "not available" if e.code == 404 else f"HTTP {e.code}")
            print(f"  FAIL  {model:<26} {why}")
        except Exception as e:
            print(f"  FAIL  {model:<26} {str(e)[:60]}")
    sys.exit()

# ---------------------------------------------------------------------------
# 3. Load the calculator's results
# ---------------------------------------------------------------------------
try:
    exceptions = read_csv(OUT_DIR, "exceptions.csv")
    payouts = {r["rep_id"]: r for r in read_csv(OUT_DIR, "payouts.csv")}
    deal_rows = read_csv(OUT_DIR, "deal_payouts.csv")
    corrections = {r["rep_id"]: r for r in read_csv(OUT_DIR, "corrections.csv")}
except FileNotFoundError:
    sys.exit("Output files missing or out of date. Run generate_data.py, "
             "then payout_calc.py.")
payees = {r["rep_id"]: r for r in read_csv(DATA_DIR, "payees.csv")}
plans = {p["plan_id"]: p for p in read_csv(DATA_DIR, "plans.csv")}

flags_by_rep = defaultdict(list)
for e in exceptions:
    flags_by_rep[e["rep_id"]].append(e)
deals_by_rep = defaultdict(list)
for d in deal_rows:
    deals_by_rep[d["rep_id"]].append(d)

# What "normal" looks like for each role, so the AI can spot outliers
peers = {}
for role in {p["role"] for p in payees.values()}:
    reps = [p for p in payees.values() if p["role"] == role]
    peers[role] = {
        "median_quota": statistics.median(float(p["annual_quota"]) for p in reps),
        "median_target_incentive": statistics.median(
            float(p["annual_target_incentive"]) for p in reps),
        "median_attainment_pct": statistics.median(
            float(payouts[p["rep_id"]]["attainment_pct"]) for p in reps),
    }

# ---------------------------------------------------------------------------
# 4. Explain each flagged rep (several reps per request)
# ---------------------------------------------------------------------------
INSTRUCTIONS = """You are a senior sales compensation analyst reviewing payout
exceptions before payroll. Be precise and practical. Use only the facts given.

For each rep, decide what most likely caused the flags. Compare the rep's
quota and target incentive with the role medians - a 10x difference usually
means a typo. A strong performer with a big quarter-end month is usually
legitimate. A rep below plan threshold earning $0 is the plan rule working.

A what-if payout has already been calculated ("proposed_corrected_payout",
with "proposed_fixes" listing the assumed fixes). Nothing has been changed:
the fixes are proposals that someone must make in the source systems (CRM,
HR or plan setup) and re-upload before payroll. Never say the system
corrected, fixed or applied anything. Do not do your own payout math; quote
the proposed payout exactly if you mention it, and judge whether the
proposed fixes look right.

Rules for the note to the rep: don't state or promise any dollar amount,
don't say the payout is correct or confirmed (the review isn't finished),
don't blame anyone, and keep it under 90 words.

Reply with a JSON array: one object per rep, in the order given, each with
exactly these keys:
  "rep_id",
  "category": one of "Setup error", "Crediting error", "Payout rule applied", "Legitimate - verify",
  "likely_cause": one or two sentences,
  "evidence": the specific numbers that support the cause,
  "recommended_action": what the comp team should do before payroll, naming
                        the source system to fix (CRM, HR system, or plan setup),
  "rep_message": a short, friendly note to the rep that follows the rules above,
  "confidence": "High", "Medium" or "Low"

REPS TO REVIEW:
"""


def rep_case(rep_id):
    """The facts about one flagged rep, as sent to the AI."""
    rep, pay = payees[rep_id], payouts[rep_id]
    flags = flags_by_rep[rep_id]
    counts = defaultdict(int)
    for f in flags:
        counts[f["check"]] += 1
    examples = []
    for f in flags:                       # up to two examples per check type
        if sum(1 for e in examples if e.startswith(f["check"])) < 2:
            examples.append(f"{f['check']}: {f['detail']} (deal {f['deal_id'] or 'n/a'})")
    top = sorted(deals_by_rep[rep_id], key=lambda d: -float(d["deal_amount"]))[:5]
    return json.dumps({
        "rep": {k: rep[k] for k in ("rep_id", "role", "region", "hire_date",
                                    "term_date", "annual_quota",
                                    "annual_target_incentive")},
        "plan_rules": plans[rep["plan_id"]],
        "payout_result": {k: pay[k] for k in (
            "bookings", "attainment_pct", "commission_rate_pct", "threshold_met",
            "capped", "annual_payout", "payout_pct_of_ti")},
        "typical_for_role": {k: round(v, 1) for k, v in peers[rep["role"]].items()},
        "proposed_corrected_payout": corrections[rep_id]["proposed_corrected_payout"],
        "proposed_fixes": corrections[rep_id]["proposed_fixes"],
        "flag_counts": dict(counts),
        "flag_examples": examples[:8],
        "largest_deals": [{k: d[k] for k in ("deal_id", "close_date", "deal_amount",
                                             "tier", "payout", "payout_pct_of_amount")}
                          for d in top],
    })


rep_ids = sorted(flags_by_rep)
if ONLY_REP:
    if ONLY_REP not in flags_by_rep:
        sys.exit(f"{ONLY_REP} has no flags. Flagged reps: {', '.join(rep_ids)}")
    rep_ids = [ONLY_REP]

if DRY_RUN:
    print(f"DRY RUN - {len(rep_ids)} flagged reps, sent {REPS_PER_CALL} per request. "
          f"First request would be:\n")
    print(INSTRUCTIONS + "\n".join(rep_case(r) for r in rep_ids[:REPS_PER_CALL]))
    print("\n(No API call made. Remove --dry-run to run it for real.)")
    sys.exit()

# Saved answers: a rerun only asks about reps that failed or whose data changed
os.makedirs(OUT_DIR, exist_ok=True)
CACHE_PATH = os.path.join(OUT_DIR, "ai_cache.json")
cache = {}
if os.path.exists(CACHE_PATH) and not FRESH:
    with open(CACHE_PATH, encoding="utf-8") as f:
        cache = json.load(f)

case_of = {r: rep_case(r) for r in rep_ids}
hash_of = {r: hashlib.sha256(case_of[r].encode("utf-8")).hexdigest() for r in rep_ids}
answers = {r: cache[r]["answer"] for r in rep_ids
           if r in cache and cache[r].get("prompt_hash") == hash_of[r]}
to_ask = [r for r in rep_ids if r not in answers]

print(f"{len(rep_ids)} flagged reps: {len(answers)} saved, {len(to_ask)} to ask Gemini.")
for start in range(0, len(to_ask), REPS_PER_CALL):
    batch = to_ask[start:start + REPS_PER_CALL]
    if start:
        time.sleep(PAUSE_SECONDS)
    print(f"  Asking about {', '.join(batch)}")
    try:
        reply = json.loads(ask_gemini(INSTRUCTIONS + "\n".join(case_of[r] for r in batch)))
        if isinstance(reply, dict):
            reply = [reply]
        got = {str(a.get("rep_id", "")).upper(): a for a in reply if isinstance(a, dict)}
        for r in batch:
            if r in got:
                answers[r] = got[r]
                cache[r] = {"prompt_hash": hash_of[r], "answer": got[r]}
        with open(CACHE_PATH, "w", encoding="utf-8") as f:
            json.dump(cache, f, indent=1)
        print(f"    answered by {used_model}")
    except Exception as e:                     # never lose the whole run
        print(f"    skipped: {str(e)[:160]}")

missing = [r for r in rep_ids if r not in answers]
reviews = []
for r in rep_ids:
    a = answers.get(r, {"category": "AI error",
                        "likely_cause": "No answer from Gemini this run.",
                        "recommended_action": "Rerun ai_explain.py to retry."})
    fix = corrections[r]
    reviews.append({
        "rep_id": r, "rep_name": payees[r]["rep_name"], "role": payees[r]["role"],
        "flags": len(flags_by_rep[r]), "annual_payout": payouts[r]["annual_payout"],
        # proposed payout comes from payout_calc.py, never from the AI
        "proposed_corrected_payout": fix["proposed_corrected_payout"],
        "proposed_fixes": fix["proposed_fixes"],
        **{k: a.get(k, "") for k in (
            "category", "likely_cause", "evidence", "recommended_action",
            "rep_message", "confidence")},
    })

with open(os.path.join(OUT_DIR, "ai_review.csv"), "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=list(reviews[0].keys()))
    writer.writeheader()
    writer.writerows(reviews)

order = ["Setup error", "Crediting error", "Payout rule applied", "Legitimate - verify"]
reviews.sort(key=lambda r: (order.index(r["category"]) if r["category"] in order
                            else len(order), r["rep_id"]))
lines = ["# AI Review of Payout Exceptions", "",
         f"{len(reviews)} flagged reps reviewed with Gemini. What-if payouts are "
         "calculated by payout_calc.py, not the AI. Nothing has been changed: "
         "fixes must be made in the source systems and re-uploaded. "
         "All data is fake (demo).", ""]
for r in reviews:
    lines += [f"## {r['rep_id']} {r['rep_name']} ({r['role']}) - {r['category']}",
              f"- **Flags:** {r['flags']}  |  **Calculated payout:** "
              f"${float(r['annual_payout']):,.0f}  |  **Confidence:** {r['confidence']}",
              f"- **Likely cause:** {r['likely_cause']}",
              f"- **Evidence:** {r['evidence']}",
              f"- **Action:** {r['recommended_action']}",
              f"- **Payout if fixed in source (what-if):** "
              f"${float(r['proposed_corrected_payout']):,.0f} - {r['proposed_fixes']}",
              f"- **Note to rep:** {r['rep_message']}", ""]
with open(os.path.join(OUT_DIR, "ai_review.md"), "w", encoding="utf-8") as f:
    f.write("\n".join(lines))
print(f"  output/ai_review.csv and output/ai_review.md written "
      f"({len(rep_ids) - len(missing)} of {len(rep_ids)} reps answered).")
if missing:
    print(f"  No answer yet for {', '.join(missing)} - rerun later to fill them in.")

# ---------------------------------------------------------------------------
# 5. Plan document vs. plan settings
# ---------------------------------------------------------------------------
if ONLY_REP:
    sys.exit()
PLAN_PROMPT = """You are auditing a sales compensation plan. Compare the plan
document that reps sign with the settings file the commission calculator uses.
List every place where they disagree or where the document is ambiguous.

How the calculator reads the settings: threshold_pct, accelerator_start and
accelerator2_start are fractions of quota (0.5 = 50%). accel_mult1 applies
between the two gates, accel_mult2 above the second gate. cap_pct_of_ti is
the payout cap as a multiple of target incentive. After the cap, dollars earn
base rate x capped_rate_mult (0 would mean nothing is paid). Only deals whose
deal type equals eligible_deal_type count.

PLAN DOCUMENT:
{doc}

SETTINGS FILE (plans.csv):
{settings}

Write a short markdown report for a comp leader. Start with one sentence on
how many conflicts you found. Then a table with columns: Plan | Item |
Plan document says | Settings say | Payout impact | Fix. Then 2-3 bullets on
which conflict to fix first and why. No preamble."""

plan_path = os.path.join(OUT_DIR, "plan_review.md")
with open("plan_document.md", encoding="utf-8") as f:
    doc = f.read()
with open(os.path.join(DATA_DIR, "plans.csv"), encoding="utf-8") as f:
    settings = f.read()
plan_hash = hashlib.sha256((doc + settings).encode("utf-8")).hexdigest()
if cache.get("_plan_review", {}).get("prompt_hash") == plan_hash and os.path.exists(plan_path):
    print("Plan review: saved answer, nothing to ask.")
    sys.exit()

print("Comparing plan_document.md with plans.csv...")
time.sleep(PAUSE_SECONDS)
try:
    report = ask_gemini(PLAN_PROMPT.format(doc=doc, settings=settings), want_json=False)
except Exception as e:
    sys.exit(f"  Plan review skipped: {str(e)[:160]}\n  Rerun later; saved reps "
             "won't be asked again.")
with open(plan_path, "w", encoding="utf-8") as f:
    f.write("# Plan Document vs. Plan Settings\n\n" + report)
cache["_plan_review"] = {"prompt_hash": plan_hash}
with open(CACHE_PATH, "w", encoding="utf-8") as f:
    json.dump(cache, f, indent=1)
print(f"  output/plan_review.md written (by {used_model}).\n\nDone. Open the .md "
      "files in VS Code and press Cmd+Shift+V for a formatted view.")
