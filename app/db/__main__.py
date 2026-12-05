"""Development seed entrypoint: python -m app.db"""

import sys

from app.core.config import settings
from app.db.dev_seed import SeedConfigurationError, seed_dev_user
from app.db.session import get_session_factory


def main() -> int:
    session = get_session_factory()()
    try:
        result = seed_dev_user(session, settings=settings)
    except SeedConfigurationError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    finally:
        session.close()

    if result.created:
        print(f"Created development user: {result.email}")
    else:
        print(f"Development user already exists: {result.email}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())