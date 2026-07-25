"""Create tables and seed the demo fixtures.

    python -m app.initdb          # create tables, seed if empty
    python -m app.initdb --reset  # drop everything first

Alembic is the right answer once the schema stabilises. For a prototype whose
model is still moving daily, drop-and-recreate is faster and has fewer ways to
go wrong mid-demo.
"""
from __future__ import annotations

import sys
from datetime import datetime, timezone

from sqlalchemy import select

from app.db import Base, SessionLocal, engine
from app.models import Application, CaseStatus, Person, PersonRole, PriorApplication
from app.routers.cases import normalise_name


def seed_prior_applications() -> None:
    """The historical archive the risk engine searches.

    In production this is a view over the real 7.5 lakh records. The Kokre entry
    is the one the demo is built to surface.
    """
    fixtures = [
        {
            "ref_no": "TVC-2021-004417",
            "applicant_name": "Sunita Ramesh Kokre",
            "claimed_caste": "Mahadev Koli",
            "division": "Pune",
            "outcome": "rejected",
            "decided_on": datetime(2021, 11, 18, tzinfo=timezone.utc),
            "ground": (
                "Affinity test not satisfied. Supporting documents did not establish "
                "pre-Constitution residence or community affiliation."
            ),
            "is_same_family_hint": True,
        },
        {
            "ref_no": "TVC-2018-001902",
            "applicant_name": "Dattatray Ganpat Kokare",
            "claimed_caste": "Mahadev Koli",
            "division": "Pune",
            "outcome": "approved",
            "decided_on": datetime(2018, 3, 7, tzinfo=timezone.utc),
            "ground": None,
            "is_same_family_hint": True,
        },
        {
            "ref_no": "TVC-2020-003318",
            "applicant_name": "Anil Kashinath Pawar",
            "claimed_caste": "Thakar",
            "division": "Nashik",
            "outcome": "approved",
            "decided_on": datetime(2020, 7, 22, tzinfo=timezone.utc),
            "ground": None,
            "is_same_family_hint": False,
        },
    ]

    with SessionLocal() as db:
        if db.scalar(select(PriorApplication).limit(1)) is not None:
            print("prior_applications already seeded, skipping")
            return
        for f in fixtures:
            db.add(PriorApplication(normalised_name=normalise_name(f["applicant_name"]), **f))
        db.commit()
        print(f"seeded {len(fixtures)} prior applications")


def seed_demo_case() -> None:
    """The Kokare case, ready for documents to be uploaded against it."""
    with SessionLocal() as db:
        if db.scalar(select(Application).where(Application.ref_no == "TVC-2026-000117")):
            print("demo case already exists, skipping")
            return

        app_row = Application(
            ref_no="TVC-2026-000117",
            applicant_name="Sunita Ramesh Kokare",
            claimed_caste="Mahadev Koli",
            division="Pune",
            status=CaseStatus.draft,
        )
        db.add(app_row)
        db.flush()

        family = [
            (PersonRole.applicant, "Sunita Ramesh Kokare"),
            (PersonRole.father, "Ramesh Dattatray Kokare"),
            (PersonRole.grandfather, "Dattatray Ganpat Kokare"),
        ]
        for role, name in family:
            db.add(
                Person(
                    application_id=app_row.id,
                    role=role,
                    name=name,
                    normalised_name=normalise_name(name),
                )
            )
        db.commit()
        print(f"seeded demo case {app_row.ref_no} ({app_row.id})")


def main() -> None:
    reset = "--reset" in sys.argv

    if reset:
        print("dropping all tables")
        Base.metadata.drop_all(engine)

    print("creating tables")
    Base.metadata.create_all(engine)

    seed_prior_applications()
    seed_demo_case()
    print("done")


if __name__ == "__main__":
    main()
