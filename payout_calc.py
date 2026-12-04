"""
Commission Payout Checker - Step 2: Payout Calculator + Exception Checks
------------------------------------------------------------------------
Reads the files made by generate_data.py, calculates every rep's payout,
runs the guardrail and data checks, and scores itself against the
answer key of planted problems.

Run it from a terminal in this folder:
    python3 payout_calc.py            full run
    python3 payout_calc.py R004       full run + a deal-by-deal walk for one rep
                                      (use this for your Excel hand-check)

It writes five files into an "output" folder:
    payouts.csv          one row per rep: bookings, attainment, payout
    monthly_payouts.csv  one row per rep per month
    deal_payouts.csv     one row per deal: payout split into base,
                         accel1, accel2 and capped
    corrections.csv      what-if: each flagged rep's payout if the proposed
                         fixes are made in the source systems (data files
                         are never changed)
    exceptions.csv       every flag, with the check that raised it

How the payout math works (same rules for every plan, settings in plans.csv):
  rate          = annual target incentive (TI) / annual quota
  up to quota   -> each booked dollar earns rate
  100%-150%     -> each booked dollar earns rate x accel_mult1
  above 150%    -> each booked dollar earns rate x accel_mult2
                   (gates set by accelerator_start / accelerator2_start)
  cap           -> once payout reaches cap_pct_of_ti x TI, further dollars
                   earn base rate x capped_rate_mult (plans.csv); tier = "capped"
  threshold     -> if year-end attainment is below threshold_pct,
                   the annual payout is $0 (commissions not earned)
Deals are walked in close-date order, so each deal's commission shows
which tier it landed in. Monthly payout = commission on deals closed that month.

Uses only the Python standard library - nothing to install.
"""

import csv
import os
import statistics
import sys
from collections import defaultdict

DATA_DIR = "data"
OUT_DIR = "output"

# --- Your Ivanti guardrails (change them here) ------------------------------
MONTH_LIMIT_PCT_OF_TI = 0.25    # any one month above 25% of annual TI
ANNUAL_LIMIT_PCT_OF_TI = 2.00   # annual payout above 200% of annual TI
DEAL_COMMISSION_LIMIT = 0.26    # commission above 26% of one deal's value


def read_csv(name):
    with open(os.path.join(DATA_DIR, name), newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_csv(name, rows, fields):
    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, name)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    print(f"  {path:<30} {len(rows):>5} rows")


# ---------------------------------------------------------------------------
# 1. Load the data
# ---------------------------------------------------------------------------
plans = {p["plan_id"]: p for p in read_csv("plans.csv")}
for p in plans.values():
    p.setdefault("capped_rate_mult", "1.0")   # older plans.csv without the column
    p.setdefault("accel_mult1", p.get("accelerator_mult", "1.0"))  # older files
    p.setdefault("accelerator2_start", "999")
    p.setdefault("accel_mult2", p["accel_mult1"])
    for k in ("threshold_pct", "accelerator_start", "accel_mult1",
              "accelerator2_start", "accel_mult2",
              "cap_pct_of_ti", "capped_rate_mult"):
        p[k] = float(p[k])

payees = {r["rep_id"]: r for r in read_csv("payees.csv")}
for r in payees.values():
    r["annual_quota"] = float(r["annual_quota"])
    r["annual_target_incentive"] = float(r["annual_target_incentive"])

deals = read_csv("deals.csv")
for d in deals:
    d["amount"] = float(d["amount"])
    d["month"] = int(d["month"])

deals_by_rep = defaultdict(list)
for d in deals:
    deals_by_rep[d["rep_id"]].append(d)

# ---------------------------------------------------------------------------
# 2. Calculate payouts - walk each rep's deals in close-date order
# ---------------------------------------------------------------------------
def calc_rep(rep, plan, rep_deals):
    """Walk one rep's deals in close-date order and pay each dollar at the
    rate for the attainment band it falls in. Returns the totals plus a
    breakdown for every deal. Used for both actual and corrected payouts."""
    quota, ti = rep["annual_quota"], rep["annual_target_incentive"]
    rate = ti / quota
    gate1 = quota * plan["accelerator_start"]          # bookings where accel 1 starts
    gate2 = quota * plan["accelerator2_start"]         # bookings where accel 2 starts
    cap = ti * plan["cap_pct_of_ti"]

    booked, earned = 0.0, 0.0
    hit_cap = False
    by_month = defaultdict(float)
    per_deal = {}
    for d in sorted(rep_deals, key=lambda x: (x["close_date"], x["deal_id"])):
        amt = d["amount"]
        # Split the deal into the dollars that fall in each attainment band
        lo, hi = booked, booked + amt
        band = lambda a, b: max(0.0, min(hi, b) - max(lo, a))
        base_dollars = band(0.0, gate1)
        accel1_dollars = band(gate1, gate2)
        accel2_dollars = band(gate2, float("inf"))
        # Pay each band at its rate until the cap is reached. Once capped,
        # the remaining dollars earn base rate x capped_rate_mult.
        comm, tiers = 0.0, []
        parts = {"base": 0.0, "accel1": 0.0, "accel2": 0.0, "capped": 0.0}
        dollars_in = {"base": 0.0, "accel1": 0.0, "accel2": 0.0, "capped": 0.0}
        for dollars, tier_rate, name in (
                (base_dollars, rate, "base"),
                (accel1_dollars, rate * plan["accel_mult1"], "accel1"),
                (accel2_dollars, rate * plan["accel_mult2"], "accel2")):
            if dollars <= 0:
                continue
            room = max(0.0, cap - earned - comm)          # commission left under the cap
            fit = min(dollars, room / tier_rate)          # dollars that fit under the cap
            if fit > 0:
                comm += fit * tier_rate
                parts[name] += fit * tier_rate
                dollars_in[name] += fit
                tiers.append(name)
            if dollars - fit > 0.005:                     # dollars past the cap
                over = (dollars - fit) * rate * plan["capped_rate_mult"]
                comm += over
                parts["capped"] += over
                dollars_in["capped"] += dollars - fit
                tiers.append("capped")
                hit_cap = True
        booked += amt
        earned += comm
        by_month[d["month"]] += comm
        per_deal[d["deal_id"]] = {"comm": comm, "parts": parts, "dollars": dollars_in,
                                  "tier": "+".join(dict.fromkeys(tiers)) or "base"}
    attainment = booked / quota
    threshold_met = attainment >= plan["threshold_pct"]
    return {"rate": rate, "cap": cap, "booked": booked, "earned": earned,
            "hit_cap": hit_cap, "by_month": by_month, "per_deal": per_deal,
            "attainment": attainment, "threshold_met": threshold_met,
            "annual_payout": earned if threshold_met else 0.0}


payout_rows, monthly_rows = [], []
deal_commission = {}           # deal_id -> (commission, tier)
deal_parts = {}                # deal_id -> commission split by tier
deal_dollars = {}              # deal_id -> deal dollars applied to each tier
results = {}

for rep_id, rep in payees.items():
    plan = plans[rep["plan_id"]]
    quota, ti = rep["annual_quota"], rep["annual_target_incentive"]
    calc = calc_rep(rep, plan, deals_by_rep[rep_id])
    rate, booked, hit_cap, by_month = (calc["rate"], calc["booked"],
                                       calc["hit_cap"], calc["by_month"])
    for deal_id, info in calc["per_deal"].items():
        deal_commission[deal_id] = (info["comm"], info["tier"])
        deal_parts[deal_id] = info["parts"]
        deal_dollars[deal_id] = info["dollars"]

    attainment = calc["attainment"]
    threshold_met = calc["threshold_met"]
    annual_payout = calc["annual_payout"]

    results[rep_id] = {"rate": rate, "by_month": by_month,
                       "annual_payout": annual_payout, "ti": ti}
    payout_rows.append({
        "rep_id": rep_id, "rep_name": rep["rep_name"], "role": rep["role"],
        "plan_id": rep["plan_id"], "region": rep["region"],
        "annual_quota": round(quota), "bookings": round(booked),
        "attainment_pct": round(attainment * 100, 1),
        "commission_rate_pct": round(rate * 100, 2),
        "threshold_met": "Yes" if threshold_met else "No",
        "capped": "Yes" if hit_cap else "No",
        "annual_target_incentive": round(ti),
        "annual_payout": round(annual_payout),
        "payout_pct_of_ti": round(annual_payout / ti * 100, 1),
    })
    for m in range(1, 13):
        amt = by_month.get(m, 0.0) if threshold_met else 0.0
        monthly_rows.append({"rep_id": rep_id, "month": m,
                             "payout": round(amt),
                             "pct_of_annual_ti": round(amt / ti * 100, 1)})

# Deal-level payouts: what each deal pays, split by tier. Reps below their
# plan threshold earn nothing, so their deals show $0.
threshold_met_by_rep = {r["rep_id"]: r["threshold_met"] for r in payout_rows}
deal_payout_rows = []
for d in sorted(deals, key=lambda x: (x["rep_id"], x["close_date"], x["deal_id"])):
    comm, tier = deal_commission[d["deal_id"]]
    parts = deal_parts[d["deal_id"]]
    paid = threshold_met_by_rep[d["rep_id"]] == "Yes"
    deal_payout_rows.append({
        "deal_id": d["deal_id"], "rep_id": d["rep_id"],
        "close_date": d["close_date"], "month": d["month"],
        "deal_amount": round(d["amount"]), "tier": tier,
        "threshold_met": threshold_met_by_rep[d["rep_id"]],
        "payout": round(comm, 2) if paid else 0,
        "payout_pct_of_amount": (round(comm / d["amount"] * 100, 2)
                                 if paid and d["amount"] else 0),
        "base_amount": round(deal_dollars[d["deal_id"]]["base"], 2),
        "accel1_amount": round(deal_dollars[d["deal_id"]]["accel1"], 2),
        "accel2_amount": round(deal_dollars[d["deal_id"]]["accel2"], 2),
        "capped_amount": round(deal_dollars[d["deal_id"]]["capped"], 2),
        "base_payout": round(parts["base"], 2) if paid else 0,
        "accel1_payout": round(parts["accel1"], 2) if paid else 0,
        "accel2_payout": round(parts["accel2"], 2) if paid else 0,
        "capped_payout": round(parts["capped"], 2) if paid else 0,
    })

# ---------------------------------------------------------------------------
# 3. Exception checks
# ---------------------------------------------------------------------------
exceptions = []


def flag(rep_id, check, detail, deal_id="", kind="Guardrail"):
    exceptions.append({"rep_id": rep_id,
                       "rep_name": payees[rep_id]["rep_name"] if rep_id in payees else "",
                       "check_type": kind, "check": check,
                       "deal_id": deal_id, "detail": detail})


# Guardrails (your Ivanti rules)
for row in payout_rows:
    if row["threshold_met"] == "No":
        flag(row["rep_id"], "Below plan threshold - no payout",
             f"Attainment {row['attainment_pct']}% is below the "
             f"{plans[row['plan_id']]['threshold_pct']:.0%} threshold; "
             f"commissions of ${sum(results[row['rep_id']]['by_month'].values()):,.0f} not paid",
             kind="Payout")

for rep_id, r in results.items():
    ti = r["ti"]
    if r["annual_payout"] > ANNUAL_LIMIT_PCT_OF_TI * ti:
        flag(rep_id, "Annual payout over 200% of TI",
             f"Payout ${r['annual_payout']:,.0f} = "
             f"{r['annual_payout'] / ti:.0%} of TI ${ti:,.0f}")
    if r["annual_payout"] > 0:
        for m, amt in sorted(r["by_month"].items()):
            if amt > MONTH_LIMIT_PCT_OF_TI * ti:
                month_deals = [d for d in deals_by_rep[rep_id] if d["month"] == m]
                top = max(month_deals, key=lambda d: deal_commission[d["deal_id"]][0])
                flag(rep_id, "One month over 25% of annual TI",
                     f"Month {m}: ${amt:,.0f} = {amt / ti:.0%} of TI; largest "
                     f"deal ${top['amount']:,.0f}", top["deal_id"])

for d in deals:
    comm, tier = deal_commission[d["deal_id"]]
    if d["amount"] > 0 and comm / d["amount"] > DEAL_COMMISSION_LIMIT:
        flag(d["rep_id"], "Commission over 26% of deal value",
             f"${comm:,.0f} on a ${d['amount']:,.0f} deal = "
             f"{comm / d['amount']:.0%} ({tier})", d["deal_id"])

# Data and crediting checks
seen = {}
for d in deals:
    rep = payees.get(d["rep_id"])
    if rep is None:
        flag(d["rep_id"], "Deal credited to unknown rep", "", d["deal_id"], "Data")
        continue
    plan = plans[rep["plan_id"]]
    if d["deal_region"] != rep["region"]:
        flag(d["rep_id"], "Deal region doesn't match rep region",
             f"{d['deal_region']} deal, rep is {rep['region']}", d["deal_id"], "Data")
    if d["deal_type"] != plan["eligible_deal_type"]:
        flag(d["rep_id"], "Deal type not eligible for plan",
             f"{d['deal_type']} deal on {rep['plan_id']} "
             f"(pays {plan['eligible_deal_type']} only)", d["deal_id"], "Data")
    if rep["term_date"] and d["close_date"] > rep["term_date"]:
        flag(d["rep_id"], "Deal closed after termination",
             f"Closed {d['close_date']}, terminated {rep['term_date']}",
             d["deal_id"], "Data")
    key = (d["rep_id"], d["customer"], d["amount"], d["close_date"])
    if key in seen:
        flag(d["rep_id"], "Possible duplicate deal",
             f"Same customer, amount and date as {seen[key]}", d["deal_id"], "Data")
    else:
        seen[key] = d["deal_id"]

# ---------------------------------------------------------------------------
# 3b. Proposed corrected payouts - a what-if, nothing is changed
# ---------------------------------------------------------------------------
# The code does the math, not the AI. This is a what-if calculation only:
# the data files are never changed. Real fixes are made in the source
# systems (CRM, HR, plan setup) and re-uploaded. For each flagged rep:
#   - deals caught by a data check (wrong region, ineligible type, closed
#     after termination, duplicate) are removed from that rep's credit
#   - a quota or target incentive 5x+ away from the role median is treated
#     as a missing/extra zero and scaled to the nearest power of 10
# Every proposed fix is listed so a person can confirm it in the source system.
import math

REMOVE_CHECKS = {"Deal region doesn't match rep region", "Deal type not eligible for plan",
                 "Deal closed after termination", "Possible duplicate deal"}
role_medians = {}
for role in {p["role"] for p in payees.values()}:
    reps = [p for p in payees.values() if p["role"] == role]
    role_medians[role] = {
        "annual_quota": statistics.median(p["annual_quota"] for p in reps),
        "annual_target_incentive": statistics.median(p["annual_target_incentive"] for p in reps)}

correction_rows = []
for rep_id in sorted({e["rep_id"] for e in exceptions}):
    rep = dict(payees[rep_id])
    plan = plans[rep["plan_id"]]
    fixes = []
    for field, label in (("annual_quota", "Quota"), ("annual_target_incentive", "Target incentive")):
        median, value = role_medians[rep["role"]][field], rep[field]
        if value > 0 and (value / median >= 5 or median / value >= 5):
            factor = 10 ** round(math.log10(median / value))
            rep[field] = value * factor
            fixes.append(f"{label} {value:,.0f} -> {rep[field]:,.0f} "
                         f"(assumes {'a dropped' if factor > 1 else 'an extra'} zero; "
                         f"role median {median:,.0f})")
    remove = {e["deal_id"]: e["check"] for e in exceptions
              if e["rep_id"] == rep_id and e["check"] in REMOVE_CHECKS and e["deal_id"]}
    for deal_id, check in remove.items():
        fixes.append(f"Remove {deal_id} ({check.lower()})")
    current = results[rep_id]["annual_payout"]
    if fixes:
        kept = [d for d in deals_by_rep[rep_id] if d["deal_id"] not in remove]
        corrected = calc_rep(rep, plan, kept)["annual_payout"]
    else:
        corrected = current
    correction_rows.append({
        "rep_id": rep_id, "rep_name": rep["rep_name"], "role": rep["role"],
        "current_payout": round(current),
        "proposed_corrected_payout": round(corrected),
        "change": round(corrected - current),
        "proposed_fixes": "; ".join(fixes) if fixes else
            "None - flags are for review only (payout as calculated)",
        "fix_in_source_system": "Yes" if fixes else "No",
    })

# ---------------------------------------------------------------------------
# 4. Write the files and score against the answer key
# ---------------------------------------------------------------------------
print("Calculating payouts and running checks...")
write_csv("payouts.csv", payout_rows, list(payout_rows[0].keys()))
write_csv("monthly_payouts.csv", monthly_rows, list(monthly_rows[0].keys()))
write_csv("deal_payouts.csv", deal_payout_rows, list(deal_payout_rows[0].keys()))
write_csv("corrections.csv", correction_rows, list(correction_rows[0].keys()))
write_csv("exceptions.csv", exceptions,
          ["rep_id", "rep_name", "check_type", "check", "deal_id", "detail"])

total = sum(r["annual_payout"] for r in payout_rows)
print(f"\nTotal payout ${total:,.0f} for {len(payout_rows)} reps. "
      f"{len(exceptions)} flags on {len({e['rep_id'] for e in exceptions})} reps.")

print("\nScorecard vs. the planted problems:")
flagged_reps = {e["rep_id"] for e in exceptions}
flagged_deals = {e["deal_id"] for e in exceptions if e["deal_id"]}
caught = 0
planted_reps = set()
planted = read_csv("planted_issues.csv")
for issue in planted:
    planted_reps.add(issue["rep_id"])
    ids = [x for x in issue["deal_id"].split(";") if x]
    hit = any(i in flagged_deals for i in ids) if ids else issue["rep_id"] in flagged_reps
    caught += hit
    print(f"  {'CAUGHT' if hit else 'MISSED':<7} {issue['issue']:<28} {issue['rep_id']}")
print(f"  {caught} of {len(planted)} caught.")

others = sorted(flagged_reps - planted_reps)
if others:
    print(f"\nAlso flagged (not planted - review these): {', '.join(others)}")

# ---------------------------------------------------------------------------
# 5. Optional: deal-by-deal walk for one rep, for the Excel hand-check
# ---------------------------------------------------------------------------
if len(sys.argv) > 1:
    rep_id = sys.argv[1].upper()
    rep = payees[rep_id]
    plan = plans[rep["plan_id"]]
    row = next(r for r in payout_rows if r["rep_id"] == rep_id)
    print(f"\n{rep_id} {rep['rep_name']} - {rep['plan_id']}, quota "
          f"${rep['annual_quota']:,.0f}, TI ${rep['annual_target_incentive']:,.0f}, "
          f"rate {row['commission_rate_pct']}%")
    print(f"{'Close date':<12}{'Deal':<8}{'Amount':>12}{'Commission':>12}  Tier")
    for d in sorted(deals_by_rep[rep_id], key=lambda x: (x["close_date"], x["deal_id"])):
        comm, tier = deal_commission[d["deal_id"]]
        print(f"{d['close_date']:<12}{d['deal_id']:<8}{d['amount']:>12,.0f}{comm:>12,.0f}  {tier}")
    print(f"Bookings ${row['bookings']:,} = {row['attainment_pct']}% of quota. "
          f"Threshold met: {row['threshold_met']}. Payout ${row['annual_payout']:,}.")
