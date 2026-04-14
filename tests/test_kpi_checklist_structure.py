"""
test_kpi_checklist_structure.py

Verification tests for BUI-94: Supply Chain AI KPI Rollout Readiness Checklist.
Asserts that the checklist document contains all required milestone gates,
blocker flags, gap notes, and structural fields needed for QA-Judge review.

AC Coverage:
- AC: Checklist contains all 4 milestone gate dates
- AC: BUI-93 is flagged as a hard blocker for Apr 29
- AC: Splits/Rejects gap note exists with May 1 deadline
- AC: All gates have Owner, Status, and Linked Issue columns
- AC: Speed prototype (BUI-90, BUI-92) dev-ready by May 19 noted
- AC: Final rollout Jul 14 milestone present
- AC: NPS + Speed dual crunch warning on Jun 2 present
"""
import os
import re

CHECKLIST_PATH = os.path.join(
    os.path.dirname(__file__), "..", "docs", "kpi-rollout-readiness-checklist.md"
)


def load_checklist() -> str:
    with open(CHECKLIST_PATH, "r", encoding="utf-8") as f:
        return f.read()


# ---------------------------------------------------------------------------
# Gate date presence tests
# ---------------------------------------------------------------------------

def test_gate1_nps_pilot_apr29_present():
    """AC — Happy Path: NPS Pilot gate (Apr 29) is present in checklist."""
    content = load_checklist()
    assert "April 29, 2026" in content or "Apr 29" in content, (
        "NPS Pilot gate date Apr 29 must appear in checklist"
    )


def test_gate2_nps_full_speed_pilot_jun2_present():
    """AC — Happy Path: NPS Full Rollout + Speed Pilot gate (Jun 2) is present."""
    content = load_checklist()
    assert "June 2, 2026" in content or "Jun 2" in content, (
        "NPS Full + Speed Pilot gate date Jun 2 must appear in checklist"
    )


def test_gate3_splits_rejects_jun16_present():
    """AC — Happy Path: Splits/Rejects Pilot gate (Jun 16) is present."""
    content = load_checklist()
    assert "June 16, 2026" in content or "Jun 16" in content, (
        "Splits/Rejects Pilot gate date Jun 16 must appear in checklist"
    )


def test_gate4_final_rollout_jul14_present():
    """AC — Happy Path: Final Full Rollout gate (Jul 14) is present."""
    content = load_checklist()
    assert "July 14, 2026" in content or "Jul 14" in content, (
        "Final rollout gate date Jul 14 must appear in checklist"
    )


# ---------------------------------------------------------------------------
# Blocker and risk flag tests
# ---------------------------------------------------------------------------

def test_bui93_flagged_as_blocker():
    """AC — Edge Case: BUI-93 (notification agent) is flagged as a BLOCKER for Apr 29."""
    content = load_checklist()
    # Both BUI-93 reference and BLOCKER label must co-occur in document
    assert "BUI-93" in content, "BUI-93 must be referenced in checklist"
    assert "BLOCKER" in content.upper(), (
        "BUI-93 must be flagged as a blocker (BLOCKER keyword required)"
    )


def test_bui88_flagged_as_risk():
    """AC — Edge Case: BUI-88 (contractor quality) is flagged as a risk."""
    content = load_checklist()
    assert "BUI-88" in content, "BUI-88 must be referenced in checklist"
    assert "Risk" in content or "risk" in content, (
        "BUI-88 contractor risk must be noted"
    )


# ---------------------------------------------------------------------------
# Splits/Rejects gap note tests
# ---------------------------------------------------------------------------

def test_splits_rejects_gap_note_exists():
    """AC — Edge Case: Splits/Rejects gap is explicitly noted (no stories in Linear)."""
    content = load_checklist()
    assert "Splits" in content and "Rejects" in content, (
        "Splits/Rejects KPI must be referenced in checklist"
    )
    assert "GAP" in content.upper(), (
        "A GAP note must exist for Splits/Rejects missing user stories"
    )


def test_splits_rejects_gap_has_may1_deadline():
    """AC — Edge Case: Gap note for Splits/Rejects specifies May 1 deadline."""
    content = load_checklist()
    assert "May 1" in content, (
        "Splits/Rejects gap must include May 1 deadline for story creation"
    )


# ---------------------------------------------------------------------------
# Speed readiness deadline tests
# ---------------------------------------------------------------------------

def test_speed_prototype_may15_validation_noted():
    """AC — Happy Path: Speed prototype (BUI-90) validation by May 15 is noted."""
    content = load_checklist()
    assert "BUI-90" in content, "BUI-90 (Speed prototype) must be referenced"
    assert "May 15" in content, (
        "Speed prototype validation deadline (May 15) must be in checklist"
    )


def test_speed_dev_ready_may19_noted():
    """AC — Happy Path: Speed recommended actions (BUI-92) dev-ready by May 19."""
    content = load_checklist()
    assert "BUI-92" in content, "BUI-92 (Speed recommended actions) must be referenced"
    assert "May 19" in content, (
        "Speed dev-complete deadline (May 19) must be in checklist"
    )


# ---------------------------------------------------------------------------
# Structural / table tests
# ---------------------------------------------------------------------------

def test_checklist_has_owner_column():
    """AC — Verification: Each gate table has an Owner column."""
    content = load_checklist()
    owner_count = content.count("Owner")
    # At minimum, Owner should appear in multiple gate tables
    assert owner_count >= 4, (
        f"Expected Owner column in at least 4 gate tables, found {owner_count}"
    )


def test_checklist_has_status_column():
    """AC — Verification: Each gate table has a Status column."""
    content = load_checklist()
    status_count = content.count("Status")
    assert status_count >= 4, (
        f"Expected Status column in at least 4 gate tables, found {status_count}"
    )


def test_dual_kpi_crunch_warning_present():
    """AC — Edge Case: Dual-KPI crunch warning for Jun 2 is present."""
    content = load_checklist()
    # Check for warning about NPS full + Speed pilot on same day
    assert "dual" in content.lower() or "Dual" in content, (
        "A dual-KPI crunch warning must be present for Jun 2"
    )


def test_architecture_pattern_documented():
    """AC — Happy Path: NPS agent architecture pattern is documented for Splits/Rejects reference."""
    content = load_checklist()
    assert "Darwin Gold" in content or "darwin gold" in content.lower(), (
        "Architecture pipeline pattern (Darwin Gold layer) must be documented"
    )
    assert "BigQuery" in content or "BQ" in content, (
        "BigQuery output step must be in architecture reference"
    )


if __name__ == "__main__":
    import pytest
    pytest.main(["-v", __file__])
