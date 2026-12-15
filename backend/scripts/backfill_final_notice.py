"""Flag discs that already hit the final-notice threshold.

Sets discs.final_notice_sent = true for every disc with at least
FINAL_NOTICE_THRESHOLD pickup notifications. Idempotent.

Usage (from backend/):
    python -m scripts.backfill_final_notice --dry-run
    python -m scripts.backfill_final_notice
"""
import argparse
import asyncio

from app.database import AsyncSessionLocal, engine
from app.repositories.disc import DiscRepository
from app.services.notification import FINAL_NOTICE_THRESHOLD


async def run(*, dry_run: bool, min_count: int) -> int:
    async with AsyncSessionLocal() as db:
        repo = DiscRepository(db)
        if dry_run:
            return await repo.count_discs_to_flag_final_notice(min_count)
        updated = await repo.flag_final_notice_by_notification_count(min_count)
        await db.commit()
        return updated


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dry-run", action="store_true", help="count only, change nothing")
    parser.add_argument("--min-count", type=int, default=FINAL_NOTICE_THRESHOLD)
    args = parser.parse_args()

    async def _go() -> int:
        try:
            return await run(dry_run=args.dry_run, min_count=args.min_count)
        finally:
            await engine.dispose()

    n = asyncio.run(_go())
    verb = "would flag" if args.dry_run else "flagged"
    print(f"{verb} {n} disc(s) with >= {args.min_count} notifications")


if __name__ == "__main__":
    main()
