from __future__ import annotations

import json
from typing import Any

from sqlalchemy.orm import Session

from soc.config import Settings
from soc.store.models import User

SEEDED_USERS: list[dict[str, str]] = [
    {"username": "alice", "role": "operator", "display_name": "Alice (Operator)"},
    {"username": "bob", "role": "operator", "display_name": "Bob (Operator)"},
    {"username": "carol", "role": "reviewer", "display_name": "Carol (Reviewer)"},
    {"username": "dan", "role": "reviewer", "display_name": "Dan (Reviewer)"},
]


def seed_users(db: Session) -> None:
    """Insert the four pre-seeded users if they do not exist. Idempotent."""
    existing = {u.username for u in db.query(User).all()}
    for spec in SEEDED_USERS:
        if spec["username"] not in existing:
            db.add(User(**spec))
    db.commit()


def load_policy(settings: Settings, policy_id: str) -> str:
    """Read a seeded policy markdown file by its filename stem."""
    path = settings.seed_dir / "policies" / f"{policy_id}.md"
    return path.read_text(encoding="utf-8")


def load_control_family(settings: Settings, family: str) -> dict[str, Any]:
    """Read a seeded control-family JSON file."""
    path = settings.seed_dir / "controls" / f"{family.lower()}.json"
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return data


def list_policies(settings: Settings) -> list[str]:
    """Return policy IDs (filename stems) found in the seed dir."""
    return sorted(p.stem for p in (settings.seed_dir / "policies").glob("*.md"))


def list_control_families(settings: Settings) -> list[str]:
    """Return control family identifiers (uppercase, e.g. 'AC')."""
    return sorted(p.stem.upper() for p in (settings.seed_dir / "controls").glob("*.json"))


def seed_all(db: Session, settings: Settings) -> None:
    """Run all idempotent seed steps. Ensures seed files are present."""
    if not (settings.seed_dir / "policies").exists():
        raise FileNotFoundError(f"Seed dir missing: {settings.seed_dir}")
    seed_users(db)
