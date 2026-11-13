# Decision Memo — Email Campaign Launch

**To:** Product / Marketing leadership
**Re:** Hillstrom email experiment — launch decision and personalization evaluation
**Recommendation in one line:** Send **Men's Email** to the full recently-active
list; **do not personalize** — targeting failed the prespecified evidence gate.

## The decision

1. **Launch Men's Email** as a uniform campaign.
2. **Do not deploy** T-learner/X-learner targeting: it did not beat uniform sending
   on held-out data with statistical confidence, and its score calibration failed.
3. **Do not launch Women's Email as the primary campaign** — it also beats no-email,
   but is dominated by Men's Email.

## Why (primary evidence)

- In the 64,000-customer randomized experiment, Men's Email produced **+$0.77
  incremental spend per customer over two weeks** (95% CI +$0.49 to +$1.05;
  multiplicity-adjusted p < 0.0001) versus no email. Visits (+7.7pp) and repeat
  purchases (+0.7pp) rose too.
- Under a 10,000-recipient capacity, holding Men's Email out on held-out data
  produced **+$0.38 incremental spend per assigned customer** (CI +$0.06 to +$0.67)
  versus sending nothing — about **+$0.97 per treated recipient**.
- Both emails' effects passed A/A calibration, negative controls, and
  falsification checks; results were independently recomputed to machine precision.

## Why not personalization

The prespecified gate required personalized targeting to beat uniform sending on
untouched data with a positive lower confidence bound, acceptable score calibration,
and cost support. It failed three of seven criteria: the advantage over uniform was
+$0.002 per customer with a confidence interval spanning zero, predicted-uplift
scores did not calibrate to observed outcomes, and the lower bound cannot cover
realistic campaign costs. The models looked strong on development data (a known
overfitting pattern) and failed to generalize. **This refusal is a finding, not a
gap**: spend-side heterogeneity was formally tested and not detected.

## Uncertainty and economics (assumptions, not observed profit)

- The +$0.77 effect is below our declared $1.00 "clearly worth it" threshold;
  viability depends on margin and cost. Illustratively: at 30% margin and $0.10
  per-email cost, capacity-constrained Men's Email nets ≈ $0.075 per contacted
  customer; break-even cost is ≈ $0.29 per email at 30% margin. At margins below
  ~10% with costs above ~$0.25, sending nothing is the better decision.
- Men's-over-Women's superiority is significant but close (CI from +$0.03); a
  future experiment could re-test the gap.

## Target population and monitoring

Results apply to customers with a purchase in the prior 12 months (2008-era data;
revalidate before scaling to new acquisition lists). Launch with a 10% holdout;
monitor incremental spend per sent email against +$0.77 (full send) with quarterly
re-estimation, unsubscribe/spam rates, and stop/re-randomize rules if the effect
falls below break-even for two consecutive waves.
