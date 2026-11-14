# Tableau outputs

`hillstrom_email_decision.twb` is a workbook skeleton authored directly from the
contract-checked extracts in `results/week3/extracts/` (ANALYSIS_PLAN.md §23.9).
Each extract CSV is wired as a text-file data source with a worksheet placeholder.

**Status: skeleton — NOT rendered or validated.** No Tableau is available in the
build environment, so only structural properties are tested
(`tests/test_tableau_workbook.py`: well-formed XML, every extract referenced).
To finish the compact, decision-oriented dashboard: open the workbook in
Tableau, refresh the seven data sources against the extract CSVs, and bind
fields onto the worksheets. Multiple redundant dashboards remain explicitly
out of scope (ANALYSIS_PLAN.md §25).
