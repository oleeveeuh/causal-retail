# Decision Memo — Email Campaign Launch

**To:** Product / Marketing leadership
**Re:** Hillstrom email experiment — launch decision and personalization evaluation
**Recommendation in one line:** Send **Men's Email** to the recently active list;
**do not deploy the tested uplift models** — neither showed a resolved held-out
advantage over CATE-ranked single-message targeting.

## The decision

1. **Launch Men's Email** as a uniform campaign.
2. **Do not deploy** T-learner/X-learner targeting: neither model showed a resolved
   held-out advantage over the capacity-constrained comparison policy, and both
   score calibrations failed.
3. **Do not launch Women's Email as the primary campaign** — it also beats no-email,
   but is dominated by Men's Email.

## Why (primary evidence)

- In the 64,000-customer randomized experiment, Men's Email produced **+$0.77
  incremental spend per customer over two weeks** (95% CI +$0.49 to +$1.05;
  multiplicity-adjusted p < 0.0001) versus no email. Visits (+7.7pp) and repeat
  purchases (+0.7pp) rose too.
- Under a 10,000-recipient capacity, sending Men's Email to the CATE-ranked top
  10,000 in held-out evaluation produced **+$0.38 incremental spend per assigned
  customer** (CI +$0.06 to +$0.67) versus sending nothing — about **+$0.97 per
  treated recipient**.
- Both emails' effects passed A/A calibration, negative controls, and
  falsification checks; results were independently recomputed to machine precision.

## Why not personalization

The declared adoption criteria required personalized targeting to beat the
capacity-constrained comparison policy — Men's Email sent to the top 10,000
recipients ranked by T-learner CATE — on untouched data, with a positive lower
confidence bound, acceptable score calibration, and cost support. **Neither learner
cleared them**: the T-learner was −$0.018 per customer (CI −$0.247 to +$0.230) and
the X-learner +$0.002 (CI −$0.249 to +$0.272) — both intervals span zero;
predicted-uplift scores did not calibrate (Spearman 0.32–0.39 vs ≥ 0.50 required);
and the lower bound cannot cover realistic campaign costs. The models looked strong
on development data (a known overfitting pattern) and failed to generalize.
**This refusal is a finding, not a gap**: spend-side heterogeneity was formally
tested and not detected. (AMENDMENTS #3 documents a gate-protocol caveat — the gate
selected the better of the two learners on held-out results — which does not affect
this outcome: both learners fail independently.)

## Uncertainty and economics (assumptions, not observed profit)

- The +$0.77 effect is below our declared $1.00 "clearly worth it" threshold;
  viability depends on margin and cost. Illustratively: at 30% margin and $0.10
  per-email cost, capacity-constrained Men's Email nets ≈ $0.075 per assigned
  customer (≈ $0.19 per contacted recipient); break-even cost is ≈ $0.29 per email
  at 30% margin. At margins below ~10% with costs above ~$0.25, sending nothing is
  the better decision.
- Men's-over-Women's superiority is significant but close (CI from +$0.03); a
  future experiment could re-test the gap.

## Target population and monitoring

Results apply to customers with a purchase in the prior 12 months (2008-era data;
revalidate before scaling to new acquisition lists). Launch with a 10% holdout;
monitor incremental spend per sent email against +$0.77 (full send) with quarterly
re-estimation, unsubscribe/spam rates, and stop/re-randomize rules if the effect
falls below break-even for two consecutive waves.
