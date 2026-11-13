# Draft Decision Memo — Uniform Campaign (Week 2)

**To:** Product / Marketing leadership
**From:** Experiment analysis (Week 2 confirmatory stage)
**Scope:** uniform campaign conclusions only. Personalization (targeted sending) is
evaluated separately in Week 3 and no claim about it is made here.

## Recommendation

**Launch the Men's Email campaign to the full recently-active customer base,
pending the margin/cost sensitivity check.** Women's Email also beats no-email on
spend but is dominated by Men's Email on every outcome.

## Primary evidence

- Two-week spend per assigned customer (primary outcome, intention-to-treat,
  64,000 randomized customers, multiplicity-controlled):
  - **Men's Email: +$0.77 per customer** (95% CI +$0.49 to +$1.05; +$770 per 1,000
    customers; Holm p < 0.0001) vs no email.
  - Women's Email: +$0.42 per customer (CI +$0.17 to +$0.68; Holm p = 0.002).
  - Men's − Women's: +$0.35 per customer (CI +$0.03 to +$0.66; Holm p = 0.031).
- Engagement rises too (visit rate +7.7pp for Men's; repeat purchase +0.7pp), but the
  revenue result stands on the spend outcome alone.
- Effects are robust to winsorization, log transformation, randomization inference,
  and regression adjustment; A/A calibration and negative controls all pass.

## Uncertainty and caveats

- The +$0.77 point estimate is **below our declared $1.00/customer practical
  threshold**. The experiment reliably resolves effects down to ~$0.32, so the
  effect is *statistically resolved*; whether it is *economically decisive* depends
  on contribution margin and contact cost, which the data do not contain.
  Illustration only (assumed, not observed): at 30% margin and $0.10 contact cost,
  Men's Email nets ≈ $0.13/customer; Women's ≈ $0.03 — Men's clears typical
  economics, Women's is marginal.
- The Men's-over-Women's margin is much weaker evidence than the launch result
  itself (CI lower bound +$0.03).
- Effects generalize to recently-active customers represented by this experiment
  (12-month purchasers, 2008 dataset era); do not extrapolate to inactive or new
  customers.

## Monitoring plan for a real launch

1. Track spend-per-sent-customer against the +$0.77 benchmark with a 10% holdout.
2. Watch unsubscribe/spam-complaint rates (not measured in this experiment).
3. Re-estimate incrementality quarterly; stop or re-randomize if the effect decays
   below break-even for two consecutive waves.

*Decision on personalized targeting: deferred to Week 3 off-policy evaluation —
no personalization claim is made or implied by this memo.*
