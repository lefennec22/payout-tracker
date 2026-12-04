# AI Review of Payout Exceptions

15 flagged reps reviewed with Gemini. What-if payouts are calculated by payout_calc.py, not the AI. Nothing has been changed: fixes must be made in the source systems and re-uploaded. All data is fake (demo).

## R004 Drew Crane (AE) - Setup error
- **Flags:** 31  |  **Calculated payout:** $1,051,248  |  **Confidence:** High
- **Likely cause:** The annual quota was entered with a dropped zero, leading to artificially massive attainment and payout percentages.
- **Evidence:** Annual quota is $137,000 compared to the role median of $1,210,000, resulting in an attainment percentage of 788.5%.
- **Action:** Update the annual quota from 137,000 to 1,370,000 in the HR system and plan setup before payroll.
- **Payout if fixed in source (what-if):** $94,625 - Quota 137,000 -> 1,370,000 (assumes a dropped zero; role median 1,210,000)
- **Note to rep:** Hi, we noticed a potential configuration issue with your quota setup in our system. We are reviewing the figures and will follow up shortly.

## R013 Logan Crane (AE) - Setup error
- **Flags:** 27  |  **Calculated payout:** $939,100  |  **Confidence:** High
- **Likely cause:** The annual target incentive was entered with an extra zero, matching the annual quota value and causing a 100% commission rate on deals.
- **Evidence:** Annual target incentive of $1,200,000 compared to the role median of $120,000, exactly matching the annual quota of $1,200,000.
- **Action:** Update the target incentive in the HR system to $120,000 before payroll.
- **Payout if fixed in source (what-if):** $93,910 - Target incentive 1,200,000 -> 120,000 (assumes an extra zero; role median 120,000)
- **Note to rep:** Hello, we noticed a potential configuration detail regarding your target incentive figures during our pre-payroll review. We are looking into it now.

## R002 Taylor Dunn (AE) - Crediting error
- **Flags:** 3  |  **Calculated payout:** $186,229  |  **Confidence:** High
- **Likely cause:** An out-of-territory deal was incorrectly credited to the rep, causing a region mismatch flag.
- **Evidence:** Deal D02213 is an EMEA deal while the rep is in AMER, with an amount of $240,000.
- **Action:** Remove deal D02213 from the rep's attainment in the CRM before payroll.
- **Payout if fixed in source (what-if):** $143,876 - Remove D02213 (deal region doesn't match rep region)
- **Note to rep:** Hi, we are currently reviewing your recent commission calculations, including a check on deal regional alignment. We will keep you updated as soon as payroll processing is ready.

## R008 Sawyer Pruitt (AE) - Crediting error
- **Flags:** 1  |  **Calculated payout:** $103,795  |  **Confidence:** High
- **Likely cause:** An ineligible deal type was credited to the rep's book, triggering a plan rule violation flag.
- **Evidence:** Deal D02214 is a Renewal deal valued at $180,000, but the plan only pays out on New deal types.
- **Action:** Remove deal D02214 from the rep's eligible bookings in the CRM before payroll.
- **Payout if fixed in source (what-if):** $87,051 - Remove D02214 (deal type not eligible for plan)
- **Note to rep:** Hi, we are currently verifying deal eligibility details for your commission report. We will touch base once the review is complete.

## R028 Reese Oakes (ISM) - Crediting error
- **Flags:** 2  |  **Calculated payout:** $29,184  |  **Confidence:** High
- **Likely cause:** The rep received credit for deals that closed after their termination date.
- **Evidence:** Deal D02215 closed on 2026-09-05 and Deal D02216 closed on 2026-11-02, both after the termination date of 2026-08-15.
- **Action:** Remove deals D02215 and D02216 in the CRM system.
- **Payout if fixed in source (what-if):** $22,143 - Remove D02215 (deal closed after termination); Remove D02216 (deal closed after termination)
- **Note to rep:** Hi, we are currently reviewing your recent deal crediting and termination dates to ensure everything is processed accurately. We will follow up soon.

## R043 Morgan Hollis (CSM) - Crediting error
- **Flags:** 1  |  **Calculated payout:** $26,539  |  **Confidence:** High
- **Likely cause:** A duplicate deal entry was recorded in the system, inflating the bookings.
- **Evidence:** Deal D02217 is a possible duplicate of deal D01883, sharing the same customer, amount, and date.
- **Action:** Remove deal D02217 in the CRM system.
- **Payout if fixed in source (what-if):** $26,098 - Remove D02217 (possible duplicate deal)
- **Note to rep:** Hi, we are currently verifying some duplicate deal flags on your account to ensure your records are clean. We will be in touch soon.

## R047 Harper Crane (CSM) - Payout rule applied
- **Flags:** 1  |  **Calculated payout:** $0  |  **Confidence:** High
- **Likely cause:** The rep's attainment was below the minimum plan threshold, resulting in no commission payout.
- **Evidence:** Attainment was 35.0%, which is below the required 50% threshold.
- **Action:** No action required; the plan rule is working as intended in the plan setup.
- **Payout if fixed in source (what-if):** $0 - None - flags are for review only (payout as calculated)
- **Note to rep:** Hi, we are reviewing your final attainment numbers against the plan rules. Thank you for your efforts this period, and we will follow up shortly.

## R006 Alex Yates (AE) - Legitimate - verify
- **Flags:** 1  |  **Calculated payout:** $134,546  |  **Confidence:** High
- **Likely cause:** A strong sales month pushed monthly earnings above the threshold, which is typical for high performance.
- **Evidence:** Month 6 payout reached $30,215, which is 25% of annual TI, driven by a large deal of $75,700.
- **Action:** No action needed in source systems as the payout calculates correctly upon review.
- **Payout if fixed in source (what-if):** $134,546 - None - flags are for review only (payout as calculated)
- **Note to rep:** Hi, your commission calculations for the quarter are currently under standard review. Thank you for your strong performance, and we will update you soon.

## R011 Morgan Vance (AE) - Legitimate - verify
- **Flags:** 1  |  **Calculated payout:** $159,338  |  **Confidence:** High
- **Likely cause:** A strong quarter-end month with large deal closures resulted in high monthly earnings, which is normal for strong attainment.
- **Evidence:** Month 9 payout was $33,742 (28% of TI) supported by a large deal D00274 worth $166,100.
- **Action:** No action needed in source systems as the payout calculations appear legitimate.
- **Payout if fixed in source (what-if):** $159,338 - None - flags are for review only (payout as calculated)
- **Note to rep:** Hi, we are performing our standard pre-payroll review on your commission statement. Great work this period, and we will share updates soon.

## R012 Emerson Irving (AE) - Legitimate - verify
- **Flags:** 2  |  **Calculated payout:** $182,400  |  **Confidence:** High
- **Likely cause:** The rep achieved strong performance with 134.7% attainment, driving high earnings in specific months due to large deal closings.
- **Evidence:** Bookings of $1,858,400 with attainment at 134.7% and monthly earnings exceeding 25% of annual target incentive in Month 6 ($30,826) and Month 10 ($42,252).
- **Action:** Verify large deal documentation in the CRM before payroll approval.
- **Payout if fixed in source (what-if):** $182,400 - None - flags are for review only (payout as calculated)
- **Note to rep:** Hi, your recent high-performing months and deal bookings are currently under review as part of our standard pre-payroll checks. We will keep you updated.

## R014 Jordan Ellery (AE) - Legitimate - verify
- **Flags:** 1  |  **Calculated payout:** $118,821  |  **Confidence:** High
- **Likely cause:** Solid performance near quota attainment with a strong closing month pushing monthly earnings above the threshold.
- **Evidence:** Attainment of 99.0% with bookings of $1,109,000 and Month 6 earnings reaching $39,611 (33% of TI) driven by an $84,400 deal.
- **Action:** Review deal validity in the CRM to confirm standard crediting.
- **Payout if fixed in source (what-if):** $118,821 - None - flags are for review only (payout as calculated)
- **Note to rep:** Hi, your strong month six results are currently undergoing routine pre-payroll verification. Thanks for your patience.

## R021 Finley Barlow (ISM) - Legitimate - verify
- **Flags:** 3  |  **Calculated payout:** $176,144  |  **Confidence:** High
- **Likely cause:** Exceptional over-attainment driven by a massive deal closing in Month 9, triggering accelerators and hitting the plan cap rules.
- **Evidence:** Attainment of 289.8% on $1,506,900 bookings, including deal D02212 of $832,000 which resulted in a Month 9 payout of $116,404.
- **Action:** Confirm large deal crediting and cap application in the CRM and plan setup.
- **Payout if fixed in source (what-if):** $176,144 - None - flags are for review only (payout as calculated)
- **Note to rep:** Hi, your impressive performance and large deal results are currently being reviewed for final pre-payroll processing.

## R022 Sawyer Yates (ISM) - Legitimate - verify
- **Flags:** 1  |  **Calculated payout:** $72,397  |  **Confidence:** High
- **Likely cause:** Solid above-target performance resulting in a strong year-end closing month that triggered a standard flag.
- **Evidence:** Attainment of 129.9% on $662,300 bookings, with Month 12 earnings of $13,794 representing 28% of the annual target incentive.
- **Action:** Verify year-end deal crediting in the CRM before payroll.
- **Payout if fixed in source (what-if):** $72,397 - None - flags are for review only (payout as calculated)
- **Note to rep:** Hello, your year-end results are currently going through our standard pre-payroll review process. We will reach out if anything is needed.

## R030 Jordan Oakes (ISM) - Legitimate - verify
- **Flags:** 1  |  **Calculated payout:** $62,938  |  **Confidence:** High
- **Likely cause:** Strong performance resulting in a high month-end payout, which is typical and legitimate.
- **Evidence:** Month 3 generated $12,616 with a largest deal of $19,800 (deal D01238), contributing to an attainment of 117.3%.
- **Action:** No action required in plan setup or systems; proceed with payroll.
- **Payout if fixed in source (what-if):** $62,938 - None - flags are for review only (payout as calculated)
- **Note to rep:** Hi, your recent high-performing month is currently under review as part of our standard checks. We appreciate your hard work and will update you shortly.

## R040 Quinn Dunn (ISM) - Legitimate - verify
- **Flags:** 1  |  **Calculated payout:** $67,591  |  **Confidence:** High
- **Likely cause:** A strong quarter-end surge with high deal attainment drove a significant month-end payout.
- **Evidence:** Month 12 reached $19,920 (40% of TI) driven by deal D01784 amounting to $26,000, bringing total attainment to 123.5%.
- **Action:** No action required; review the payout as calculated.
- **Payout if fixed in source (what-if):** $67,591 - None - flags are for review only (payout as calculated)
- **Note to rep:** Hi, thank you for the strong close to the year. We are reviewing your year-end results and will share updates as soon as our checks are complete.
