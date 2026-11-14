"""Tableau workbook skeleton contract (plan §23.9).

The workbook in dashboard/ is authored directly from the extract contract.
Only what is verifiable without Tableau is asserted here: the file exists,
is well-formed XML rooted at <workbook>, and wires every extract CSV as a
data source. Rendering/validation requires Tableau and is explicitly out of
scope (see dashboard/README.md).
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

DASHBOARD = Path(__file__).resolve().parents[1] / "dashboard"
WORKBOOK = DASHBOARD / "hillstrom_email_decision.twb"

EXTRACTS = [
    "calibration",
    "cost_sensitivity",
    "experiment_overview",
    "outcome_hierarchy",
    "policy_comparison",
    "segment_effects",
    "treatment_effects",
]


def test_workbook_exists_and_is_wellformed_xml():
    assert WORKBOOK.exists(), "dashboard workbook skeleton is missing"
    root = ET.parse(WORKBOOK).getroot()
    assert root.tag == "workbook"


def test_workbook_references_every_extract():
    text = WORKBOOK.read_text()
    for name in EXTRACTS:
        assert f"{name}.csv" in text, f"workbook does not reference {name}.csv"
    connections = text.count("class='textfile'")
    assert connections >= len(EXTRACTS)
