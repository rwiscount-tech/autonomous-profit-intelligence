import hashlib
import json
from collections import defaultdict
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from random import Random
from uuid import UUID

from app.enterprise_schema_v1 import metadata

CENT = Decimal("0.01")
TABLES = tuple(table for table in metadata.sorted_tables if table.name != "dataset")


def money(value) -> Decimal:
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


def encode(value):
    if isinstance(value, Decimal):
        return format(money(value), "f")
    if isinstance(value, (date, UUID)):
        return str(value)
    raise TypeError(f"Unsupported canonical value type: {type(value).__name__}")


def canonical(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), default=encode).encode()


def fingerprint(rows_for) -> str:
    digest = hashlib.sha256(b"enterprise-business-v1\n")
    for table in TABLES:
        digest.update(table.name.encode() + b"\n")
        for row in rows_for(table):
            digest.update(canonical(dict(row)) + b"\n")
    return digest.hexdigest()


class Records:
    def __init__(self, seed: int):
        self.rng = Random(seed)
        self.identity = Random(seed ^ 0x87569ABCDF)
        self.rows: dict[str, list[dict]] = defaultdict(list)

    def add(self, table: str, **fields) -> dict:
        row = {"id": UUID(int=self.identity.getrandbits(128), version=4), **fields}
        self.rows[table].append(row)
        return row

    def sorted_rows(self, table):
        return sorted(self.rows[table.name], key=lambda row: row["id"])
