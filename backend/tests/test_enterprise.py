from collections import Counter
from decimal import Decimal
from pathlib import Path
import os

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import insert, text
from sqlalchemy.exc import DBAPIError, IntegrityError

from app.config import Settings
from app.database import create_database_engine
from app.enterprise import overview
from app.enterprise_schema_v1 import enterprise
from app.main import create_app
from synthetic import storage
from synthetic.config import Config
from synthetic.generate import generate
from synthetic.validation import validate_database, validate_manifest


@pytest.fixture(scope="module")
def settings():
    settings = Settings()
    if not settings.postgres_db.endswith("_phase2_test"):
        pytest.fail("Set POSTGRES_DB to the dedicated *_phase2_test database")
    return settings


@pytest.fixture(scope="module")
def engine(settings):
    engine = create_database_engine(settings)
    yield engine
    engine.dispose()


@pytest.fixture
def connection(engine):
    with engine.connect() as connection:
        with connection.begin() as transaction:
            connection.execute(text("SET LOCAL statement_timeout = '30s'"))
            yield connection
            transaction.rollback()


@pytest.fixture
def generated(connection, monkeypatch, tmp_path):
    monkeypatch.setattr(storage, "MANIFESTS", tmp_path)
    config = Config(profile="small", seed=19057, months=24)
    result = storage.persist(connection, config)
    return config, result


def role_settings(settings, role):
    key = "ENTERPRISE_APP_PASSWORD" if role == "profit_app" else "ENTERPRISE_READER_PASSWORD"
    return settings.model_copy(update={
        "postgres_user": role, "postgres_password": SecretStr(os.environ[key]),
    })


def test_seed_reproducibility_and_business_variation():
    config = Config(profile="small", seed=22, months=12)
    first, first_manifest = generate(config)
    _, repeated = generate(config)
    alternate, alternate_manifest = generate(config.model_copy(update={"seed": 23}))
    assert first_manifest == repeated
    assert alternate_manifest["fingerprint"] != first_manifest["fingerprint"]
    assert [row["quantity"] for row in first.rows["sale"]] != [
        row["quantity"] for row in alternate.rows["sale"]
    ]


def test_schema_and_financial_precision(connection, generated):
    assert connection.scalar(text("""
        SELECT numeric_scale FROM information_schema.columns
        WHERE table_schema='enterprise' AND table_name='invoice' AND column_name='total'
    """)) == 2
    existing = connection.execute(enterprise.select()).mappings().one()
    with pytest.raises(IntegrityError), connection.begin_nested():
        connection.execute(insert(enterprise), dict(existing))
    with pytest.raises(IntegrityError), connection.begin_nested():
        connection.execute(text("UPDATE enterprise.sale SET store_id = '00000000-0000-0000-0000-000000000001'"))
    with pytest.raises(IntegrityError), connection.begin_nested():
        connection.execute(text("UPDATE enterprise.sale SET quantity = 0"))


@pytest.mark.parametrize(("sql", "check"), [
    ("UPDATE enterprise.invoice SET total = total + 0.01", "invoice_totals"),
    ("UPDATE enterprise.payment SET amount = amount + 0.01", "allocations"),
    ("UPDATE enterprise.contract SET start_date = start_date + 1", "terms"),
    ("UPDATE enterprise.authorized_exception SET start_date = start_date - 500", "exceptions"),
    ("UPDATE enterprise.refund SET quantity = quantity + 1000000", "returns"),
])
def test_reconciliation_rejects_corruption(connection, generated, sql, check):
    connection.execute(text(sql))
    with pytest.raises(ValueError, match=check):
        validate_database(connection, storage.dataset_row(connection), check_fingerprint=False)


def test_overview_contribution_and_periods(connection, generated):
    result = overview(connection)
    annual = result.latest_complete_12_months
    full = result.full_period
    assert result.status == "generated"
    assert result.enterprise_name == "Meridian Retail Group"
    assert result.fact_count == generated[1]["fact_count"]
    assert full.net_sales > annual.net_sales
    independent = connection.execute(text("""
        SELECT (SELECT sum(gross - discount - recognized_cogs) FROM enterprise.sale)
             + (SELECT sum(recovered_cogs - amount) FROM enterprise.refund)
             - (SELECT sum(cost) FROM enterprise.fulfillment)
    """)).scalar_one()
    assert full.contribution_profit == independent
    assert full.contribution_profit == full.net_sales - full.recognized_cogs - full.variable_fulfillment_costs
    assert full.net_sales == full.gross_sales - full.discounts - full.refunds
    assert abs(annual.net_sales - Decimal("5000000")) < 250000


def test_manifest_ground_truth_and_comparisons(connection, generated):
    _, report = generated
    meta = storage.dataset_row(connection)
    path = storage.manifest_path(meta["fingerprint"])
    assert path.is_file()
    manifest = storage.read_manifest(meta["fingerprint"])
    assert all(count == 5 for count in report["case_counts"].values())
    assert len(manifest["cases"]) == 30
    assert len(Counter(item["category"] for item in manifest["cases"])) == 3
    labels = {item["subtype"]: item for item in manifest["cases"] if item["genuine"]}
    assert labels["duplicate_invoice"]["impact"][0]["classification"] == "unpaid_invoiced_exposure"
    assert labels["duplicate_payment"]["impact"][0]["classification"] == "realized_cash_overpayment"
    assert all(not item["impact"] for item in manifest["cases"] if not item["genuine"])
    assert validate_manifest(connection, manifest, meta) == report["case_counts"]
    next(item for item in manifest["cases"] if item["genuine"])["impact"][0]["amount"] = "1.23"
    with pytest.raises(ValueError, match="inconsistent"):
        validate_manifest(connection, manifest, meta)


def test_regeneration_safety(connection, generated):
    config, original = generated
    repeat = storage.persist(connection, config)
    assert repeat["status"] == "verified_noop"
    assert repeat["fingerprint"] == original["fingerprint"]
    replacement = config.model_copy(update={"seed": config.seed + 1})
    with pytest.raises(ValueError, match="--regenerate"):
        storage.persist(connection, replacement)
    assert storage.dataset_row(connection)["fingerprint"] == original["fingerprint"]
    new = storage.persist(connection, replacement, regenerate=True)
    assert new["fingerprint"] != original["fingerprint"]
    assert new["counts"]["enterprise"] == 1
    assert Path(storage.manifest_path(original["fingerprint"])).exists()


@pytest.mark.parametrize("role", ["profit_reader", "profit_app"])
def test_actual_postgres_permission_boundaries(settings, role):
    role_engine = create_database_engine(role_settings(settings, role))
    try:
        with role_engine.connect() as connection:
            assert connection.scalar(text("SELECT current_user")) == role
            assert connection.scalar(text("SELECT NOT rolsuper FROM pg_roles WHERE rolname=current_user"))
            assert connection.scalar(text("SELECT count(*) FROM enterprise.sale")) == 0
            for operation in (
                "UPDATE enterprise.vendor SET name = name",
                "CREATE TABLE enterprise.attempt (id int)",
                "SELECT fingerprint FROM enterprise.dataset",
                "SELECT config FROM enterprise.dataset",
                "SELECT * FROM public.alembic_version",
            ):
                with pytest.raises(DBAPIError) as error, connection.begin_nested():
                    connection.execute(text(operation))
                assert error.value.orig.sqlstate == "42501"
            if role == "profit_reader":
                with pytest.raises(DBAPIError), connection.begin_nested():
                    connection.execute(text("SELECT id FROM enterprise.dataset"))
    finally:
        role_engine.dispose()


def test_empty_api_has_no_metrics_or_labels(settings):
    with TestClient(create_app(role_settings(settings, "profit_app"))) as client:
        response = client.get("/api/v1/enterprise/overview")
        assert response.status_code == 200
        assert response.json() == {"status": "uninitialized"}
        assert client.get("/health/ready").status_code == 200
        assert client.get("/evaluation/test.manifest.json").status_code == 404


def test_generated_api_uses_read_only_connection(engine, settings, monkeypatch, tmp_path):
    from sqlalchemy import delete

    from app.enterprise_schema_v1 import dataset
    from synthetic.records import TABLES

    monkeypatch.setattr(storage, "MANIFESTS", tmp_path)
    config = Config(profile="small", seed=7531, months=12)
    with engine.begin() as connection:
        assert storage.dataset_row(connection) is None
        report = storage.persist(connection, config)
    try:
        with TestClient(create_app(role_settings(settings, "profit_app"))) as client:
            response = client.get("/api/v1/enterprise/overview")
        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "generated"
        assert body["fact_count"] == report["fact_count"]
        assert body["latest_complete_12_months"] == report["periods"]["annual"]
        assert body["full_period"] == report["periods"]["full"]
        assert all(key not in body for key in ("config", "seed", "cases", "fingerprint"))
    finally:
        with engine.begin() as connection:
            storage.lock_dataset(connection)
            current = storage.dataset_row(connection)
            if current and current["fingerprint"] == report["fingerprint"]:
                connection.execute(delete(dataset))
                for table in reversed(TABLES):
                    connection.execute(delete(table))
