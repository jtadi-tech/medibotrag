"""Development seed entrypoint: python -m app.db"""

import sys

from app.core.config import settings
from app.db.analytics_seed import seed_analytics_data
from app.db.dev_seed import SeedConfigurationError, prune_extraneous_dev_users, seed_dev_users
from app.db.session import get_session_factory
from app.services.access_policy import ensure_default_grants


def main() -> int:
    session = get_session_factory()()
    try:
        if settings.seed_dev_prune_extraneous:
            removed = prune_extraneous_dev_users(session)
            if removed:
                print(f"Removed {removed} non-canonical development user(s).")

        results = seed_dev_users(session, settings=settings)
        grants_added = ensure_default_grants(session)
        if grants_added:
            print(f"Added {grants_added} default role-collection grant(s).")
        claims_added, encounters_added = seed_analytics_data(session)
        if claims_added:
            print(f"Seeded {claims_added} analytics insurance claim row(s).")
        if encounters_added:
            print(f"Seeded {encounters_added} analytics clinical encounter row(s).")
    except SeedConfigurationError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    finally:
        session.close()

    created = [r for r in results if r.created]
    existing = [r for r in results if not r.created]

    for result in created:
        print(f"Created development user: {result.email}")
    for result in existing:
        print(f"Development user already exists: {result.email}")

    if not created and not existing:
        print("No development users configured.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())