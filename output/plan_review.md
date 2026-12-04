# Plan Document vs. Plan Settings

I found a total of 5 conflicts between the plan document and the settings file.

| Plan | Item | Plan document says | Settings say | Payout impact | Fix |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **AE-2026** | Accelerator 2 Start | > 160% of quota (`1.6`) | `1.5` | Reps hit the 2.0x accelerator 10% too early in the calculator, overpaying commissions between 150-160%. | Change `accelerator2_start` to `1.6` in the settings file. |
| **ISM-2026** | Cap | Payout capped at 2.0x TI | `2.5`x TI (`cap_pct_of_ti`) | Reps can earn up to 2.5x TI before capping, overpaying high-performing ISMs by 0.5x TI. | Change `cap_pct_of_ti` to `2.0` in the settings file. |
| **CSM-2026** | Threshold | 80% of quota (`0.8`) | `0.5` | Reps start earning commission at 50% attainment instead of 80%, incorrectly paying out early attainment. | Change `threshold_pct` to `0.8` in the settings file. |
| **CSM-2026** | Credit Metric | Renewal ACV and expansion bookings | `Renewal ACV` (eligible deal type: Renewal) | Expansion bookings are completely ignored by the calculator because the deal type filter is strictly set to "Renewal". | Update settings/calculator logic to include expansion deals, or clarify the document. |
| **All Plans** | Post-Cap Rate | No commission paid after cap (AE); Base rate paid after cap (ISM, CSM) | `capped_rate_mult` = `1.0` (Base rate paid for all) | AE document states 0 commission post-cap, but the system pays the base rate (`1.0`), resulting in unintended payouts for over-achieving AEs. | Align AE document and settings file regarding post-cap payout (either set AE `capped_rate_mult` to `0` or update the document). |

* **Fix the AE Accelerator 2 start (`1.5` vs `1.6`) first.** This is a direct math error on a core tier boundary that affects every high-performing AE on payout calculations immediately.
* **Fix the CSM Threshold (`0.5` vs `0.8`) and Credit Metric next.** Paying CSMs at 50% when the legal contract promises 80% creates immediate financial exposure and breach-of-contract risk, compounded by the system silently dropping expansion revenue.
* **Fix the ISM Cap (`2.0` vs `2.5`) and AE Post-Cap Rate last.** These involve financial overpay/policy misalignments at the extreme high-end of performance, which affect fewer reps and occur later in the plan year.