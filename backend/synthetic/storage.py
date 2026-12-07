import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import perf_counter

from sqlalchemy import Connection, delete, insert, select, text

from app.enterprise_schema_v1 import dataset

from .generate import generate
from .records import TABLES, canonical
from .validation import validate_database, validate_manifest

MANIFESTS = Path("/evaluation")


def dataset_row(connection: Connection):
    return connection.execute(select(dataset)).mappings().one_or_none()


def lock_dataset(connection):
    connection.execute(text("SELECT pg_advisory_xact_lock(456283201)"))


def manifest_path(fingerprint: str) -> Path:
    return MANIFESTS / f"{fingerprint}.manifest.json"


def read_manifest(fingerprint):
    return json.loads(manifest_path(fingerprint).read_bytes())


def publish_manifest(manifest):
    path = manifest_path(manifest["fingerprint"])
    content = canonical(manifest) + b"\n"
    if path.exists():
        if path.read_bytes() != content:
            raise ValueError("An existing manifest differs from the generated manifest")
        return
    with NamedTemporaryFile(dir=MANIFESTS, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)


def persist(connection, config, regenerate=False):
    started = perf_counter()
    lock_dataset(connection)
    old = dataset_row(connection)
    if old is not None:
        old_manifest = read_manifest(old["fingerprint"])
        if old_manifest["config"] == config.model_dump(mode="json"):
            validate_database(connection, old)
            validate_manifest(connection, old_manifest, old)
            return {"status": "verified_noop", "fingerprint": old["fingerprint"],
                    "duration_seconds": round(perf_counter() - started, 3)}
        if not regenerate:
            raise ValueError("A different dataset exists. Supply --regenerate to replace it.")
        validate_database(connection, old)
    elif any(connection.scalar(select(table.c.id).limit(1)) for table in TABLES):
        raise ValueError("Enterprise records exist without dataset metadata; replacement refused.")

    records, manifest = generate(config)
    if old is not None:
        connection.execute(delete(dataset))
        for table in reversed(TABLES):
            connection.execute(delete(table))
    for table in TABLES:
        rows = records.sorted_rows(table)
        for offset in range(0, len(rows), 2000):
            connection.execute(insert(table), rows[offset:offset + 2000])
    meta = dict(
        id=1, enterprise_id=records.rows["enterprise"][0]["id"], start_date=config.start,
        end_date=config.end, config=config.operational_config(), fingerprint=manifest["fingerprint"],
    )
    connection.execute(insert(dataset), meta)
    del records
    summary = validate_database(connection, meta)
    summary["case_counts"] = validate_manifest(connection, manifest, meta)
    publish_manifest(manifest)
    return {"status": "generated", "fingerprint": manifest["fingerprint"],
            "duration_seconds": round(perf_counter() - started, 3), **summary}
