"""
Commission Payout Checker - Step 1: Fake Data Generator
--------------------------------------------------------
Creates realistic but 100% made-up comp data for 50 reps on 3 plans
(AE, ISM, CSM) across 12 months of 2026, with a few problems planted
on purpose so the payout checker has something to catch.

Run it from a terminal in this folder:
    python generate_data.py        (Windows)
    python3 generate_data.py       (Mac)

It writes four files into a "data" folder:
    plans.csv           - plan rules (threshold, accelerator, cap)
    payees.csv          - reps, roles, regions, quotas, target incentive
    deals.csv           - closed deals credited to reps, by month
    planted_issues.csv  - the answer key: what was planted, and where

Uses only the Python standard library - nothing to install.
Change SEED to get a different (but repeatable) data set.
"""

import csv
import os
import random
from datetime import date

SEED = 2026
YEAR = 2026
OUT_DIR = "data"

random.seed(SEED)

# ---------------------------------------------------------------------------
# 1. Plans - the rules the payout calculator will apply on Wednesday
# ---------------------------------------------------------------------------
# threshold_pct:      no commission until attainment reaches this level
# accelerator_start:  attainment where accelerator 1 kicks in (1.00 = 100%)
# accel_mult1:        rate multiplier from accelerator_start to accelerator2_start
# accelerator2_start: attainment where accelerator 2 kicks in (1.50 = 150%)
# accel_mult2:        rate multiplier above accelerator2_start (up to the cap)
# cap_pct_of_ti:      payout cap as a multiple of target incentive (TI)
# capped_rate_mult:   dollars past the cap earn base rate x this
# eligible_deal_type: which bookings count toward this plan
PLANS = [
    {"plan_id": "AE-2026", "role": "AE", "credit_metric": "New ACV",
     "eligible_deal_type": "New", "threshold_pct": 0.50,
     "accelerator_start": 1.00, "accel_mult1": 1.5,
     "accelerator2_start": 1.50, "accel_mult2": 2.0, "cap_pct_of_ti": 3.0,
     "capped_rate_mult": 1.0},
    {"plan_id": "ISM-2026", "role": "ISM", "credit_metric": "New ACV",
     "eligible_deal_type": "New", "threshold_pct": 0.40,
     "accelerator_start": 1.00, "accel_mult1": 1.5,
     "accelerator2_start": 1.50, "accel_mult2": 2.0, "cap_pct_of_ti": 2.5,
     "capped_rate_mult": 1.0},
    {"plan_id": "CSM-2026", "role": "CSM", "credit_metric": "Renewal ACV",
     "eligible_deal_type": "Renewal", "threshold_pct": 0.50,
     "accelerator_start": 1.00, "accel_mult1": 1.5,
     "accelerator2_start": 1.50, "accel_mult2": 2.0, "cap_pct_of_ti": 2.0,
     "capped_rate_mult": 1.0},
]

# Headcount, typical annual quota and target incentive (TI) by role
ROLE_SETUP = {
    "AE":  {"count": 15, "quota": 1_200_000, "ti": 120_000, "deals": (20, 32)},
    "ISM": {"count": 25, "quota":   500_000, "ti":  50_000, "deals": (45, 70)},
    "CSM": {"count": 10, "quota": 2_000_000, "ti":  30_000, "deals": (30, 50)},
}

REGIONS = ["AMER", "EMEA", "APAC"]
REGION_WEIGHTS = [0.55, 0.30, 0.15]

FIRST = ["Alex", "Jordan", "Taylor", "Morgan", "Casey", "Riley", "Jamie",
         "Avery", "Quinn", "Parker", "Reese", "Drew", "Skyler", "Cameron",
         "Hayden", "Logan", "Rowan", "Emerson", "Finley", "Sawyer",
         "Blake", "Kendall", "Peyton", "Dakota", "Harper", "Ellis"]
LAST = ["Anders", "Brooks", "Calder", "Dunn", "Ellery", "Foster", "Grant",
        "Hollis", "Irving", "Jensen", "Keller", "Lowry", "Mercer", "Nash",
        "Oakes", "Pruitt", "Quill", "Rhodes", "Sutter", "Tolan", "Vance",
        "Whitley", "Yates", "Zeller", "Barlow", "Crane"]
CO_A = ["Summit", "Granite", "Bluewater", "Northpeak", "Ironwood", "Silverline",
        "Redrock", "Clearview", "Harbor", "Pinecrest", "Brightpath", "Keystone"]
CO_B = ["Logistics", "Health", "Systems", "Foods", "Energy", "Retail",
        "Manufacturing", "Financial", "Labs", "Freight", "Media", "Builders"]

# Quarter-end months get more bookings, like real life
MONTH_WEIGHTS = [6, 7, 11, 6, 7, 11, 6, 7, 11, 7, 8, 13]


def fake_name(used):
    while True:
        name = f"{random.choice(FIRST)} {random.choice(LAST)}"
        if name not in used:
            used.add(name)
            return name


def fake_customer():
    return f"{random.choice(CO_A)} {random.choice(CO_B)}"


def random_date_in_month(month):
    return date(YEAR, month, random.randint(1, 28))


# ---------------------------------------------------------------------------
# 2. Payees
# ---------------------------------------------------------------------------
payees = []
used_names = set()
rep_num = 1
for role, setup in ROLE_SETUP.items():
    managers = [fake_name(used_names) for _ in range(3 if role == "ISM" else 2)]
    for _ in range(setup["count"]):
        region = random.choices(REGIONS, REGION_WEIGHTS)[0]
        # Quotas vary +/-15% around the role standard, rounded to $10K
        quota = round(setup["quota"] * random.uniform(0.85, 1.15), -4)
        payees.append({
            "rep_id": f"R{rep_num:03d}",
            "rep_name": fake_name(used_names),
            "role": role,
            "plan_id": f"{role}-2026",
            "region": region,
            "manager": random.choice(managers),
            "hire_date": date(random.randint(2018, 2025),
                              random.randint(1, 12), 1).isoformat(),
            "term_date": "",
            "annual_quota": int(quota),
            "annual_target_incentive": setup["ti"],
        })
        rep_num += 1

# ---------------------------------------------------------------------------
# 3. Deals - each rep gets a target attainment, then bookings to match it
# ---------------------------------------------------------------------------
deals = []
deal_num = 1


def add_deal(rep, month, amount, deal_type, region=None, customer=None):
    global deal_num
    deals.append({
        "deal_id": f"D{deal_num:05d}",
        "rep_id": rep["rep_id"],
        "close_date": random_date_in_month(month).isoformat(),
        "month": month,
        "deal_type": deal_type,
        "amount": int(round(amount, -2)),
        "deal_region": region or rep["region"],
        "customer": customer or fake_customer(),
    })
    deal_num += 1
    return deals[-1]


for rep in payees:
    setup = ROLE_SETUP[rep["role"]]
    deal_type = "Renewal" if rep["role"] == "CSM" else "New"
    # Most reps land 70-130%; a few stars and a few strugglers
    attainment = max(0.25, random.gauss(0.97, 0.22))
    total = rep["annual_quota"] * attainment
    n = random.randint(*setup["deals"])
    sizes = [random.lognormvariate(0, 0.45) for _ in range(n)]
    scale = total / sum(sizes)
    for s in sizes:
        month = random.choices(range(1, 13), MONTH_WEIGHTS)[0]
        add_deal(rep, month, s * scale, deal_type)

# ---------------------------------------------------------------------------
# 4. Plant the problems (the answer key goes to planted_issues.csv)
# ---------------------------------------------------------------------------
issues = []
by_role = {r: [p for p in payees if p["role"] == r] for r in ROLE_SETUP}

# Issue 1: quota typo - an AE's quota is missing a zero.
rep = by_role["AE"][3]
correct = rep["annual_quota"]
rep["annual_quota"] = correct // 10
issues.append({
    "issue": "Quota setup error",
    "rep_id": rep["rep_id"], "deal_id": "",
    "detail": f"Annual quota entered as {rep['annual_quota']:,} instead of "
              f"{correct:,} (dropped a zero).",
    "should_trip": "Payout >200% of annual target; commission >26% on deals; "
                   "single month >25% of annual",
})

# Issue 2: a giant deal - legitimate, but it should still be reviewed.
rep = by_role["ISM"][5]
d = add_deal(rep, 9, rep["annual_quota"] * 1.6, "New",
             customer="Granite Freight (enterprise expansion)")
issues.append({
    "issue": "Giant deal",
    "rep_id": rep["rep_id"], "deal_id": d["deal_id"],
    "detail": f"One September deal of {d['amount']:,} is 160% of the rep's "
              "annual quota. Real, but needs review.",
    "should_trip": "Single month >25% of annual; likely payout cap",
})

# Issue 3: territory mis-credit - an EMEA deal credited to an AMER rep.
amer_ae = next(p for p in by_role["AE"] if p["region"] == "AMER"
               and p["rep_id"] != by_role["AE"][3]["rep_id"])
d = add_deal(amer_ae, 6, 240_000, "New", region="EMEA",
             customer="Northpeak Media (EMEA subsidiary)")
issues.append({
    "issue": "Territory mis-credit",
    "rep_id": amer_ae["rep_id"], "deal_id": d["deal_id"],
    "detail": "EMEA deal credited to an AMER rep.",
    "should_trip": "Deal region does not match rep region",
})

# Issue 4: wrong deal type - a renewal credited to a new-business AE plan.
ae = by_role["AE"][7]
d = add_deal(ae, 11, 180_000, "Renewal",
             customer="Keystone Health (renewal)")
issues.append({
    "issue": "Ineligible deal type",
    "rep_id": ae["rep_id"], "deal_id": d["deal_id"],
    "detail": "Renewal booking credited to a rep on the AE (New ACV) plan.",
    "should_trip": "Deal type not eligible for rep's plan",
})

# Issue 5: terminated rep still getting credit.
rep = by_role["ISM"][12]
rep["term_date"] = date(YEAR, 8, 15).isoformat()
# A departed rep wouldn't book much: drop their post-term deals,
# then leave two stray credits for the checker to catch.
deals[:] = [d for d in deals
            if not (d["rep_id"] == rep["rep_id"]
                    and d["close_date"] > rep["term_date"])]
late = [add_deal(rep, 9, 28_000, "New"), add_deal(rep, 11, 41_000, "New")]
issues.append({
    "issue": "Credit after termination",
    "rep_id": rep["rep_id"],
    "deal_id": ";".join(d["deal_id"] for d in late),
    "detail": f"Rep terminated {rep['term_date']} but still credited with "
              f"{len(late)} deal(s) closed afterward.",
    "should_trip": "Close date after term date",
})

# Issue 6: duplicate deal - same deal booked twice.
src = next(d for d in deals if d["rep_id"] == by_role["CSM"][2]["rep_id"])
dup = dict(src)
dup["deal_id"] = f"D{deal_num:05d}"
deal_num += 1
deals.append(dup)
issues.append({
    "issue": "Duplicate deal",
    "rep_id": src["rep_id"],
    "deal_id": f"{src['deal_id']};{dup['deal_id']}",
    "detail": "Same customer, amount and close date booked twice.",
    "should_trip": "Duplicate customer + amount + close date",
})

# Issue 8: target incentive typo - an extra zero makes the commission
# rate 10x too high. The annual 200%-of-TI guardrail misses it (the TI is
# inflated too), so only the per-deal 26% check catches it.
rep = by_role["AE"][12]
correct_ti = rep["annual_target_incentive"]
rep["annual_target_incentive"] = correct_ti * 10
issues.append({
    "issue": "Target incentive setup error",
    "rep_id": rep["rep_id"], "deal_id": "",
    "detail": f"Target incentive entered as {rep['annual_target_incentive']:,} "
              f"instead of {correct_ti:,} (extra zero), so the rate is 10x too high.",
    "should_trip": "Commission over 26% of deal value (annual guardrail misses it)",
})

# Issue 7: a rep who finishes below plan threshold - should earn $0.
rep = by_role["CSM"][6]
plan = next(p for p in PLANS if p["plan_id"] == rep["plan_id"])
rep_deals = [d for d in deals if d["rep_id"] == rep["rep_id"]]
factor = rep["annual_quota"] * 0.35 / sum(d["amount"] for d in rep_deals)
for d in rep_deals:
    d["amount"] = int(round(d["amount"] * factor, -2))
issues.append({
    "issue": "Below plan threshold",
    "rep_id": rep["rep_id"], "deal_id": "",
    "detail": f"Rep finished at about 35% of quota; the {rep['plan_id']} "
              f"threshold is {plan['threshold_pct']:.0%}, so payout should be $0.",
    "should_trip": "Annual attainment below plan threshold",
})

deals.sort(key=lambda d: (d["close_date"], d["deal_id"]))

# ---------------------------------------------------------------------------
# 5. Write the files
# ---------------------------------------------------------------------------
os.makedirs(OUT_DIR, exist_ok=True)


def write_csv(name, rows):
    path = os.path.join(OUT_DIR, name)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f"  {path:<28} {len(rows):>5} rows")


print("Writing fake comp data...")
write_csv("plans.csv", PLANS)
write_csv("payees.csv", payees)
write_csv("deals.csv", deals)
write_csv("planted_issues.csv", issues)

total = sum(d["amount"] for d in deals)
print(f"\nDone. {len(payees)} reps, {len(deals)} deals, ${total:,.0f} total bookings.")
print(f"{len(issues)} problems planted - see data/planted_issues.csv for the answer key.")
