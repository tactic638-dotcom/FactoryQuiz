import argparse
from uuid import UUID

from app.application.services.assessment_projection import replay_assessment
from app.infrastructure.db_context import DbContext
from app.infrastructure.models import AssessmentVersionModel
from sqlalchemy import select


def main() -> None:
    parser = argparse.ArgumentParser(description="Rebuild the assessment catalog from its events")
    parser.add_argument("--kind", choices=("quiz", "poll"))
    parser.add_argument("--id", type=UUID)
    args = parser.parse_args()
    if args.id and not args.kind:
        parser.error("--id requires --kind")
    db = DbContext.from_env()
    try:
        table = AssessmentVersionModel
        query = select(table.kind, table.assessment_id).distinct().order_by(table.kind, table.assessment_id)
        if args.kind:
            query = query.where(table.kind == args.kind)
        if args.id:
            query = query.where(table.assessment_id == args.id)
        with db.engine.connect() as connection:
            targets = connection.execute(query).all()
        if args.id and not targets:
            parser.error("assessment has no events")
        for kind, assessment_id in targets:
            work = db.unit_of_work()
            with work.transaction():
                version = replay_assessment(work, kind, assessment_id)
            print(f"{kind} {assessment_id}: projected through version {version}")
        print(f"Rebuilt {len(targets)} assessment projections")
    finally:
        db.close()


if __name__ == "__main__":
    main()
