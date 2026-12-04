# Commission Payout Checker

A working demo of a pre-payroll control for sales commissions. It calculates incentive
payouts, catches setup and crediting errors before they reach payroll, shows what each
payout would be once the error is fixed in the source system, and uses AI to explain
each exception in plain English.

**[View the live report](https://lefennec22.github.io/payout-tracker/)** · **[Watch the 3-minute demo](https://www.loom.com/share/f990404711724affb67d1345d36883f1)** · All data is fake.

## Results on the demo data

| | |
| --- | --- |
| Reps and plans | 50 reps on 3 plans (AE, ISM, CSM), about 2,200 deals |
| Planted problems caught | 8 of 8 |
| Overpayment caught before payroll | about $1.87M on $5.35M of calculated payout |
| Plan document conflicts found by AI | 5 of 5 |

## How it works

1. **Calculate** (`payout_calc.py`): every deal is paid at the rate for the attainment band
   it falls in: base rate, accelerator 1 (100–150% of quota), accelerator 2 (above 150%),
   then a payout cap. Reps below the plan threshold earn $0. All settings are per plan in
   `data/plans.csv`.
2. **Check:** payout guardrails (any month over 25% of target incentive, annual payout
   over 200%, any deal paying over 26% of its value) plus data checks (territory
   mismatch, ineligible deal type, deal after termination, duplicate deals).
3. **What-if:** for each flagged rep, the code recalculates the payout as if the error
   were fixed. **Nothing is changed.** Fixes are made in the source systems (CRM, HR,
   plan setup) and re-uploaded.
4. **Explain** (`ai_explain.py`): Google Gemini sorts each exception (setup error,
   crediting error, plan rule, or legitimate), explains the likely cause, recommends
   an action, and drafts a note to the rep. It also compares the signed plan document
   with the calculator's settings and lists conflicts.
5. **Report** (`build_report.py`): one HTML page with the results and the review queue.

## Design decisions

- **The AI explains; the code does the math.** In testing, the AI categorized every
  exception correctly but got 2 of 6 corrected payouts wrong (off by up to $20K). So
  every dollar figure comes from code, and the AI is told never to calculate payouts.
- **The tool never changes data.** It proposes fixes and routes them to the system of
  record, so the audit trail stays clean.
- **More than one guardrail.** A target incentive typo passes the annual 200% check,
  because the inflated target raises the limit too. Only the per-deal 26% check catches it.
- **Built to fail safely.** If the AI is slow or unavailable, the calculation and the
  exceptions list still run. AI answers are saved, retried, and spread across models.

## Run it yourself

Requires Python 3.10+ and nothing else to install.

```
python3 generate_data.py    # fake reps, plans and deals, with 8 planted problems
python3 payout_calc.py      # payouts, exceptions, what-if corrections
python3 ai_explain.py       # AI explanations (needs a free Gemini API key)
python3 build_report.py     # the HTML report
```

For the AI step, get a free key at [Google AI Studio](https://aistudio.google.com) and
set it as the `GEMINI_API_KEY` environment variable. Never put the key in the code.
Free-tier prompts may be used by Google to improve its products, so use only fake data
on the free tier.

## Files

| File | What it is |
| --- | --- |
| `data/plans.csv` | Plan rules: threshold, two accelerator gates, cap, post-cap rate |
| `data/payees.csv`, `data/deals.csv` | Fake reps and closed deals |
| `data/planted_issues.csv` | Answer key for the planted problems |
| `plan_document.md` | Fake plan language reps sign, with 5 planted conflicts |
| `output/payouts.csv` | One row per rep: bookings, attainment, payout |
| `output/deal_payouts.csv` | One row per deal: dollars and payout by tier |
| `output/exceptions.csv` | Every flag and the check that raised it |
| `output/corrections.csv` | What-if payout for each flagged rep and the proposed fixes |
| `output/ai_review.md` | AI explanation for each flagged rep |
| `output/plan_review.md` | AI comparison of the plan document and plan settings |

## In production

The calculation would run in the company's commissions system of record (SAP Commissions,
Xactly, Varicent or similar). The AI layer would run only on flagged exceptions, through
the company's approved enterprise AI platform, so payout data stays inside the company.

---

Built by **Barton Taylor**, Revenue Operations and Incentive Compensation leader.
[LinkedIn](https://www.linkedin.com/in/barttaylor22/)
