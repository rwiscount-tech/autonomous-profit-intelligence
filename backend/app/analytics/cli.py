import sys

from sqlalchemy.exc import SQLAlchemyError

from app.config import Settings
from app.database import create_database_engine

from .baseline import configure_read_only, run_baseline
from .contracts import AnalysisRequest


def main():
    request = AnalysisRequest.model_validate_json(sys.stdin.read().strip() or "{}")
    engine = create_database_engine(Settings())
    try:
        with engine.connect() as connection:
            result = run_baseline(configure_read_only(connection), request)
        print(result.model_dump_json())
        return 0
    except (SQLAlchemyError, ValueError) as exc:
        print(f"Analytical execution failed: {type(exc).__name__}", file=sys.stderr)
        return 1
    finally:
        engine.dispose()


if __name__ == "__main__":
    sys.exit(main())
