# Overbill

**A CAM and lease audit desk for commercial tenants.**

Every year the landlord sends a reconciliation statement: here is what the building cost, here is your share. Tenants pay it. The statement is almost never checked line by line — against the lease's exclusions, its cap, its management-fee clause and the tenant's actual pro-rata share — and the money that leaks out is real.

Overbill recomputes the statement against the lease, line by line, and turns each finding into a dispute letter that names the term it rests on.

![Recovery](docs/screenshots/overview.png)

## The evidence this is built on

**Documented, recurring pain from tenants and property managers:**
- r/CommercialRealEstate, 2025: "Anyone else had issues with CAM charges, property taxes, or rent escalations in commercial leases?" — tenants describing paying whatever arrives (20 comments). https://www.reddit.com/r/CommercialRealEstate/comments/1n89f21/anyone_else_had_issues_with_cam_charges_property/
- r/CommercialRealEstate, 2025: "CAM Horror Stories — share your messiest CAMs" — a former property manager describing a client's books after the fact. https://www.reddit.com/r/CommercialRealEstate/comments/1nvvgx5/cam_horror_stories_share_your_messiest_cams_youve/
- r/CommercialRealEstate, 2024: a gym tenant whose CAM went from about $830/month to double in two years (44 comments). https://www.reddit.com/r/CommercialRealEstate/comments/1c1pipb/land_lord_and_property_manager_hiking_up_cam/
- r/CommercialRealEstate, 2023: inept property management and CAM reconciliation issues. https://www.reddit.com/r/CommercialRealEstate/comments/134rc5u/dealing_with_inept_property_management_cam/

**Money is already being spent on exactly this, with published prices:** commercial lease/CAM audits are sold as self-serve software at $49–$199 per location, as a flat-fee desk audit at $325–$450 per location, and on contingency at 30–50% of the recovery (LeaseAudit HQ's 2026 fee comparison: https://leaseaudithq.com/compare/commercial-lease-audit-contingency-fee-vs-flat-fee-2026/). Expense-reduction consultants already white-label CAM audits as a service line (https://www.camaudit.io/partners/resources/expense-reduction-consultants/expense-reduction-consultant-cam-audit).

**The recurrence is structural:** it is an annual true-up per lease, so the work repeats every year for every tenant, and the lease terms that decide it (cap, base year, exclusions, management fee) do not change often.

## What it does

1. **Models the lease**: square footage and building rentable area, the pro-rata share actually billed, the cap (cumulative or non-cumulative), the management-fee cap, exclusions, base year, and the lease section each term comes from.
2. **Imports the statement**: expense lines by category and the amount billed to the tenant.
3. **Recomputes** the charge with five rules, each producing a finding with an amount and an explanation:
   - excluded categories (capital, marketing, legal — per the lease) are removed from the pass-through pool;
   - the management fee is recomputed at the lease's percentage of *allowable* CAM, not on the gross statement;
   - the tenant's pro-rata share is recomputed from square footage instead of trusting the billed percentage;
   - the annual cap is applied per square foot against the prior year's recomputed charge;
   - the arithmetic is checked, and an under-billing is flagged rather than quietly ignored.
4. **Drafts the dispute letter**: the recomputed amount, each finding with its explanation, the credit requested, a 30-day response window.
5. **Tracks the outcome**: open, sent, recovered, rejected, with recovered dollars totalled.

![Audit detail](docs/screenshots/audit.png)

## Run it

```bash
pip install -r requirements.txt
python3 -m overbill seed     # 2 properties, 10 leases, 2 years of statements with planted issues
python3 -m overbill serve    # http://127.0.0.1:8000
```

`python3 -m overbill audit` prints the recomputation to the terminal. Tests: `python3 -m pytest -q` — 10 tests covering exclusions, the management-fee cap, pro-rata recomputation, the cap rule, the letter, and the API flow.

## What actually works

- The five rules are real arithmetic over real inputs, not heuristics: on the demo portfolio they find **$131,143** of overcharge on $949,451 billed across 20 tenant-years.
- Every finding carries the number, the rule and the sentence that explains it, and the letter is generated from the same findings — the working paper and the demand are the same object.
- The cap rule uses the prior year's *recomputed* charge per square foot, so a landlord cannot inflate the base the cap is applied to.
- A tenant billed at the correct share still gets findings when the statement itself contains excluded or over-capped items, which is the common case.

## What does not work, and the honest limits

- **Statement import is a schema, not a parser.** Expenses arrive as categories and amounts; this does not read a landlord's PDF reconciliation or a Yardi export. Real statements need extraction, and that is the next hard piece.
- **The lease terms are typed in by a human.** No lease PDF reading, no clause extraction. The product is honest about it: the terms screen is the source of truth, and a wrong term produces a wrong audit.
- **Base-year leases are modelled but not fully audited.** The base-year column exists; the expense stop comparison is not implemented.
- **It is a tenant-side tool.** Landlords would use it to check their own allocations before sending statements; that is a different product surface.
- **Demo data is synthetic**, with issues planted so the engine has something to find.

## Who pays, and what for

- **Buyer:** the tenant — a multi-site retail, restaurant or clinic operator paying CAM on 5–200 locations, where a 5% error is real money; and the tenant-rep broker or lease auditor who does this for a book of clients.
- **What they pay today:** $49–$199 per location for self-serve audit software, $325–$450 per location for a flat-fee desk audit, or 30–50% of whatever is recovered on contingency (published 2026 fee comparison, linked above). That is the price this has to beat.
- **Price:** per location per year, priced under the flat-fee audit and well under contingency, with a portfolio tier for operators above ~20 locations.
- **Why it can win:** the incumbent model is a service that reads the lease and the statement by hand; the arithmetic is deterministic, and the only real moat is a lease-term library per tenant that compounds across years.

## Why now

CAM and tax reconciliations got more aggressive as building costs rose — insurance and property taxes in particular moved sharply, and tenants absorbed the increases without checking the allocation. At the same time the audit product that used to require a consultant is now priced per location, which means the buyer is already shopping.

## The hardest part

Not the arithmetic — that is a few hundred lines. It is getting the lease terms right from a 60-page document, and getting the expense detail out of whatever format the landlord's property manager sends. Both are extraction problems; both decide whether the audit is right. The second hardest thing is that a wrong audit costs the tenant credibility with the landlord, so every finding must cite the clause.

## What I would build next

1. Lease PDF reading with clause citations for cap, base year, exclusions, management fee and pro-rata basis.
2. Statement extraction from the PDFs and exports landlords actually send.
3. Base-year and expense-stop audit for office leases.
4. Portfolio view: which landlords and properties systematically overbill, which is the argument that gets a lease renegotiated.
5. Multi-year trend per tenant, so the cap is applied against audited history rather than the landlord's number.

## Layout

```
overbill/
  engine.py    the five audit rules, recomputation and findings
  letters.py   dispute letter generated from the findings
  seed.py      demo portfolio with planted issues
  api.py       FastAPI app and routes
  web/         single-page UI (no build step)
tests/         10 tests across rules, letters, API
```

## Licence

MIT. Demo data is synthetic.
