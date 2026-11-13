# Hillstrom Email Experiment: Pre-Analysis Plan

## 1. Purpose and governance

This study will determine whether retailer should send Men's Email, Women's Email, or no email and whether personalized targeting produces more incremental value than a uniform campaign.

This plan must be committed before treatment-effect results are calculated.

Any later amendment must record:

- Original specification
- Revised specification
- Reason for change
- Whether outcomes or treatment contrasts had already been viewed
- Whether resulting analysis is confirmatory or exploratory

Published solutions and reported treatment effects will not be consulted until independent analysis is complete.

## 2. Study design

- Unit: customer
- Population: customers who purchased during preceding 12 months
- Arms:
  1. Men's Email
  2. Women's Email
  3. No Email
- Assignment: randomized
- Outcome window: two weeks after assignment
- Analysis: intention-to-treat
- Confirmatory population: all eligible randomized customers

Results generalize to recently active customers represented by experiment, not necessarily inactive, unidentified, or newly acquired customers.

## 3. Business decisions

### Campaign decision

Determine whether either email produces sufficient incremental spend to justify launch.

### Campaign-selection decision

Determine whether Men's Email or Women's Email produces greater incremental value.

### Targeting decision

Under a maximum capacity of 10,000 recipients, determine whether personalized targeting outperforms:

- No campaign
- Men's Email for everyone
- Women's Email for everyone
- Best uniform campaign
- Prespecified simple targeting rule

## 4. Causal estimands

For outcome \(Y\), estimate:

### Men's Email effect

\[
ATE_M = E[Y(\text{Men's}) - Y(\text{Control})]
\]

### Women's Email effect

\[
ATE_W = E[Y(\text{Women's}) - Y(\text{Control})]
\]

### Campaign difference

\[
ATE_{M-W} = E[Y(\text{Men's}) - Y(\text{Women's})]
\]

Report:

- Absolute treatment effect
- Relative effect when meaningful
- 95% confidence interval
- Adjusted p-value
- Practical interpretation in customer and dollar units

## 5. Outcome hierarchy

### Primary outcome: spend per assigned customer

Mean dollars spent during two-week outcome window across every assigned customer, including customers with zero spend.

Report:

- Incremental spend per customer
- Incremental spend per 1,000 assigned customers
- Relative change from control as supporting context
- 95% confidence interval
- Break-even contact-cost and margin sensitivity

### Key secondary outcome: site return rate

Proportion of assigned customers visiting website within two-week window (`visit = 1`).

This will be called site return or visit rate—not retention—because longer-term customer retention is unobserved.

Report:

- Percentage-point treatment effect
- Relative change from control
- Incremental visits per 1,000 assigned customers
- 95% confidence interval

### Secondary outcome: repeat-purchase rate

Proportion of assigned customers completing purchase within two-week window (`conversion = 1`).

Because customers purchased during preceding year, this may be interpreted as short-term repeat purchase, not long-term retention.

Report:

- Percentage-point treatment effect
- Relative change from control
- Incremental purchases per 1,000 assigned customers
- 95% confidence interval

### Descriptive mechanism metrics

- Conversion among visitors
- Spend among purchasers
- Decomposition of spend into visit, conversion, and purchase-value components

These condition on post-treatment behavior and will not replace intention-to-treat outcomes.

## 6. Multiple-testing structure

### Primary family

Apply Holm correction across three spend contrasts:

1. Men's Email versus control
2. Women's Email versus control
3. Men's Email versus Women's Email

### Secondary family

Apply Holm correction across six comparisons:

- Three visit-rate contrasts
- Three conversion-rate contrasts

Secondary significance will not replace unsupported primary outcome evidence.

## 7. Causal assumptions

Interpretation relies on:

- Random treatment assignment
- Consistency of treatment definitions
- No interference between customers
- Positivity across all three arms
- No treatment-dependent outcome missingness
- Correct separation of pre-treatment and post-treatment variables

Potential violations and their consequences will be reported.

## 8. Data provenance and integrity

- Download data through documented source
- Record source URL, retrieval date, file size, and SHA-256 checksum
- Do not commit raw data unless redistribution rights are confirmed
- Create data dictionary classifying every field as:
  - Identifier
  - Pre-treatment covariate
  - Treatment
  - Post-treatment outcome
- Verify row count and unit of observation
- Check duplicates
- Audit missingness and valid ranges
- Preserve immutable raw-data layer

## 9. Randomization diagnostics

Before treatment-effect estimation:

- Confirm treatment-arm counts
- Run sample-ratio-mismatch test
- Compare prespecified covariates using standardized mean differences
- Run omnibus balance test as secondary diagnostic
- Estimate treatment-assignment propensity from pre-treatment covariates as a falsification check
- Confirm treatment cannot be meaningfully predicted from pre-treatment features

Covariate adjustment will remain prespecified regardless of individual balance-test results.

## 10. Precision and detectable effects

Before viewing treatment contrasts:

- Estimate control-group outcome rates and spend variance
- Calculate minimum detectable effects for each outcome
- Express MDEs in percentage points, dollars per customer, and units per 1,000 customers
- Compare MDEs with effects considered practically meaningful
- Do not report retrospective observed power

Low power will be interpreted as unresolved evidence, not proof of no effect.

## 11. Confirmatory treatment-effect estimation

### Unadjusted analysis

- Difference in mean spend
- Difference in visit proportions
- Difference in conversion proportions

### Regression adjustment

Use centered pre-treatment covariates:

- Recency
- Historical spend
- Prior men's-category purchase
- Prior women's-category purchase
- New-customer indicator
- Purchase channel
- Geographic category

Apply fully interacted regression adjustment with treatment-by-covariate interactions and heteroskedasticity-robust standard errors.

### CUPED-style adjustment

Use historical spending as pre-treatment precision variable.

Report:

- Correlation with outcome
- Estimated variance reduction
- Adjusted treatment effect
- Change in confidence-interval width

CUPED results supplement rather than replace unadjusted randomized estimates.

## 12. Resampling and randomization inference

### Stratified bootstrap

- Resample customers separately within each treatment arm
- Preserve treatment-arm structure
- Use fixed random seeds
- Produce customer-level bootstrap confidence intervals for spend and policy value

### Randomization inference

- Permute treatment assignments according to original three-arm randomization structure
- Test sharp null of no treatment effect
- Report permutation-based p-values as sensitivity analysis

### Repeated subsampling

After final model and policy specifications are frozen:

- Re-estimate results across repeated customer subsamples
- Track effect direction, interval width, segment ranking, and policy ranking
- Use results to assess stability, not to select favorable specifications

### Prohibited resampling

Do not use:

- SMOTE
- Outcome-based over- or undersampling
- Converter oversampling without corrective weighting
- Post-treatment stratification

These approaches would alter target population or distort treatment-effect estimates.

## 13. Spend-distribution robustness

Spend is expected to be zero-inflated and right-skewed.

Primary estimand remains mean spend per assigned customer because dollars are additive.

Sensitivity analyses:

- Stratified nonparametric bootstrap
- Randomization inference
- Two-part decomposition:
  1. Purchase probability
  2. Spend among purchasers
- Winsorized or transformed spend only as secondary robustness checks

Transformed outcomes will not replace primary dollar-scale result.

## 14. Heterogeneous treatment effects

### Prespecified moderators

- Historical spend
- Recency
- Purchase channel
- New versus established customer
- Previous men's-category purchase
- Previous women's-category purchase

### Confirmatory heterogeneity analysis

- Treatment-by-covariate interaction models
- Omnibus heterogeneity tests
- Stratified estimates for prespecified segments
- Multiplicity-aware interpretation
- No conclusions based only on subgroup point-estimate rankings

### Exploratory conditional effects

Estimate conditional average treatment effects using:

- T-learner
- X-learner
- Optional causal forest if diagnostics and sample size support it

Exploratory segments and nonlinear effects will be labeled accordingly.

## 15. Honest sample splitting and cross-fitting

Before outcome modeling:

- Create deterministic 60/40 development/evaluation split
- Stratify split by treatment arm
- Record split seed and immutable assignment manifest
- Use development data for feature decisions, model selection, and hyperparameters
- Use evaluation data once for final policy comparison

Confirmatory arm-level effects may use full randomized sample because specifications are fixed independently of policy learning.

Within development data:

- Use cross-fitting for nuisance models
- Generate out-of-fold outcome predictions
- Prevent evaluation outcomes from influencing model selection
- Retain identical folds across comparable models

## 16. Personalized-policy candidates

Compare:

1. No email
2. Men's Email for everyone
3. Women's Email for everyone
4. Best uniform campaign selected on development data
5. Prespecified simple business-rule policy
6. T-learner policy
7. X-learner policy
8. Optional causal-forest policy

Do not add new model families after evaluation results are viewed.

Under 10,000-recipient constraint:

- Rank customers using development-selected policy
- Treat top 15.625% of eligible customers
- Assign remaining customers to no email
- Allow policy to choose Men's or Women's Email when supported

## 17. Off-policy evaluation

Use known randomized treatment probabilities.

Estimate held-out policy value with:

- Inverse propensity weighting
- Doubly robust/AIPW estimation
- Cross-fitted nuisance models
- Customer-level stratified bootstrap intervals

Report:

- Incremental spend per customer
- Incremental spend per 1,000 customers
- Incremental conversions per 1,000 customers
- Effective sample size
- Policy coverage
- Treatment allocation
- 95% confidence interval

Use Qini, AUUC, and uplift-at-k only as secondary ranking diagnostics.

## 18. Uplift calibration

On evaluation data:

- Group customers by predicted uplift
- Compare predicted and observed incremental outcomes
- Plot uplift calibration by score band
- Test whether ranking remains monotonic
- Report instability in small or extreme score groups
- Compare complex policies with simple segment rules

High ranking performance without calibrated policy value will not justify deployment.

## 19. Personalization adoption rule

Recommend personalization only when:

- Held-out policy value exceeds best uniform strategy
- Lower 95% confidence bound exceeds best uniform strategy
- Effective sample size and overlap diagnostics are acceptable
- Performance is not driven by one unstable subgroup
- Result remains directionally stable under repeated subsampling
- Cost and margin sensitivity supports practical value

Otherwise recommend best supported uniform policy or no campaign.

## 20. Falsification and calibration checks

### A/A calibration

- Randomly divide control customers into pseudo-treatment groups
- Repeat at least 1,000 times
- Confirm nominal false-positive rate is approximately preserved
- Inspect p-value and confidence-interval calibration

### Treatment-label falsification

- Shuffle treatment labels
- Re-run core estimators
- Confirm estimated effects and policy value collapse toward null

### Negative-control outcomes

Estimate apparent treatment effects on pre-treatment variables such as historical spend and recency. Material effects would indicate implementation or randomization problems.

### Estimator comparisons

Compare:

- Unadjusted versus adjusted estimates
- Analytical versus bootstrap intervals
- IPW versus doubly robust policy value
- Simple versus complex policy stability
- Multiple development split seeds without changing final evaluation set

## 21. Business-value sensitivity

Observed data do not contain contribution margin or contact cost.

Calculate:

\[
\text{Net Value}
=
(\text{Incremental Spend} \times \text{Margin})
-
\text{Contact Cost}
\]

Evaluate prespecified grid of:

- Gross margins
- Email costs
- Recipient capacities

Report:

- Break-even contact cost
- Break-even gross margin
- Preferred campaign by scenario
- Whether personalization changes decision frontier

Do not report observed profit or ROI.

## 22. Decision framework

| Spend effect | Site-return effect | Interpretation |
|---|---|---|
| Positive and resolved | Positive and resolved | Strong launch evidence |
| Positive and resolved | Unresolved | Revenue evidence with uncertain engagement mechanism |
| Unresolved | Positive and resolved | Engagement increased without demonstrated business value |
| Unresolved | Unresolved | Insufficient evidence for launch |
| Negative and resolved | Any result | Do not launch based on observed business outcome |

Repeat-purchase effect provides supporting evidence about mechanism and practical value.

Campaign will not be declared successful solely because it increases visits or repeat purchases without supported incremental spend.

## 23. Deliverables

1. Frozen pre-analysis plan and amendment log
2. Data provenance record and data dictionary
3. SQL data-quality and experiment tables
4. Randomization and power report
5. Confirmatory treatment-effect report
6. Heterogeneity and targeting-policy report
7. Machine-readable metrics artifact
8. One-page product decision memo
9. Compact Tableau decision dashboard
10. Reproducible code, fixed seeds, tests, and environment lock
11. Plan-to-artifact traceability matrix

## 24. Interpretation rules

- Statistical significance does not imply practical value
- Failure to reject does not prove no effect
- Exploratory heterogeneity does not become confirmatory after discovery
- Predicting purchase is not equivalent to predicting treatment effect
- Post-treatment conditioning will not be interpreted as total causal effect
- Complex policy must beat simple policy on untouched data
- Negative or unresolved personalization results remain valid findings
- No causal claims will extend beyond randomized population without additional assumptions

## 25. Scope limits

Project will not include:

- Real-time serving
- Workflow orchestration
- Agentic AI
- Deep-learning model search
- Multiple dashboards
- Unrelated infrastructure work
- Model families added after holdout evaluation

Success is a defensible product decision supported by calibrated causal evidence—not a complex platform or forced model win.