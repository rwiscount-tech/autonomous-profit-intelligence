"""Isolated Docker generation and verification entry point."""

import argparse
import json
import sys
from time import perf_counter

from alembic import command
from alembic.config import Config as AlembicConfig
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.config import Settings
from app.database import create_database_engine

from .config import Config
from .generate import generate
from .records import canonical
from .storage import dataset_row, lock_dataset, persist, read_manifest
from .validation import validate_database, validate_manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("migrate")
    generation = commands.add_parser("generate")
    generation.add_argument("--profile", choices=("small", "demo", "evaluation"), default="demo")
    generation.add_argument("--seed", type=int)
    generation.add_argument("--start")
    generation.add_argument("--months", type=int)
    generation.add_argument("--expense-cases", type=int)
    generation.add_argument("--procurement-cases", type=int)
    generation.add_argument("--margin-cases", type=int)
    generation.add_argument("--regenerate", action="store_true")
    validate = commands.add_parser("validate")
    validate.add_argument("--with-manifest", action="store_true")
    validate.add_argument("--reproduce", action="store_true")
    args = parser.parse_args()
    if args.command == "validate" and args.reproduce and not args.with_manifest:
        parser.error("--reproduce requires --with-manifest for the isolated case configuration")
    engine = None
    try:
        if args.command == "migrate":
            command.upgrade(AlembicConfig("alembic.ini"), "head")
            print("Alembic upgraded to head")
            return 0
        engine = create_database_engine(Settings())
        with engine.begin() as connection:
            connection.execute(text("SET LOCAL statement_timeout = '5min'"))
            if args.command == "generate":
                values = {key: value for key, value in vars(args).items()
                          if key not in {"command", "regenerate"} and value is not None}
                result = persist(connection, Config.model_validate(values), args.regenerate)
            else:
                started = perf_counter()
                lock_dataset(connection)
                meta = dataset_row(connection)
                if meta is None:
                    raise ValueError("Dataset is uninitialized")
                result = validate_database(connection, meta)
                result["fingerprint"] = meta["fingerprint"]
                result["database_bytes"] = connection.scalar(text("SELECT pg_database_size(current_database())"))
                if args.with_manifest:
                    manifest = read_manifest(meta["fingerprint"])
                    result["case_counts"] = validate_manifest(connection, manifest, meta)
                result["validation_seconds"] = round(perf_counter() - started, 3)
                if args.reproduce:
                    started = perf_counter()
                    config = Config.model_validate(manifest["config"])
                    reproduced_records, repeat = generate(config)
                    del reproduced_records
                    if repeat["fingerprint"] != meta["fingerprint"]:
                        raise ValueError("Reproduced fingerprint differs from persisted fingerprint")
                    if args.with_manifest and canonical(repeat) != canonical(manifest):
                        raise ValueError("Reproduced manifest differs from stored manifest")
                    other_seed = (config.seed + 1) % (2**63)
                    alternate_records, alternate = generate(config.model_copy(update={"seed": other_seed}))
                    del alternate_records
                    if repeat["fingerprint"] == alternate["fingerprint"]:
                        raise ValueError("Changing the seed did not change the fingerprint")
                    result["alternate_seed_fingerprint"] = alternate["fingerprint"]
                    result["reproduction_seconds"] = round(perf_counter() - started, 3)
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0
    except SQLAlchemyError as exc:
        print(f"Dataset operation failed: {type(exc).__name__} "
              f"(SQLSTATE {getattr(exc.orig, 'sqlstate', None)})", file=sys.stderr)
        return 1
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(f"Dataset operation failed: {exc}", file=sys.stderr)
        return 1
    finally:
        if engine is not None:
            engine.dispose()


if __name__ == "__main__":
    sys.exit(main())
