from __future__ import annotations

from sqlalchemy.orm import Session

from soc.config import Settings
from soc.store.models import User
from soc.store.seed import (
    SEEDED_USERS,
    list_control_families,
    list_policies,
    load_control_family,
    load_policy,
    seed_users,
)


def test_seed_users_is_idempotent(db: Session) -> None:
    seed_users(db)
    seed_users(db)

    rows = db.query(User).all()
    assert len(rows) == len(SEEDED_USERS)
    assert {r.username for r in rows} == {u["username"] for u in SEEDED_USERS}


def test_seeded_policy_is_readable(settings: Settings) -> None:
    policies = list_policies(settings)
    assert "sample-access-management" in policies
    text = load_policy(settings, "sample-access-management")
    assert "Access Management Policy" in text


def test_seeded_ac_family_has_expected_controls(settings: Settings) -> None:
    families = list_control_families(settings)
    assert "AC" in families
    family = load_control_family(settings, "AC")
    ids = [c["id"] for c in family["controls"]]
    assert {"AC-2", "AC-3", "AC-6"}.issubset(ids)


def test_seeded_au_and_ia_families_exist(settings: Settings) -> None:
    families = list_control_families(settings)
    assert "AU" in families
    assert "IA" in families
    au = load_control_family(settings, "AU")
    ia = load_control_family(settings, "IA")
    assert {c["id"] for c in au["controls"]} == {"AU-2", "AU-3"}
    assert {c["id"] for c in ia["controls"]} == {"IA-2", "IA-4"}
