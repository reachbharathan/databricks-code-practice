"""Tests for the pure parts of dbpractice.schema_review (no Spark session needed)."""

import json
from types import SimpleNamespace

import pytest
from pyspark.sql.types import (
    DecimalType,
    IntegerType,
    LongType,
    StringType,
    StructType,
    TimestampType,
)

from dbpractice import schema_review


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        ("", "bigint"),
        ("   ", "bigint"),
        ("1", "bigint"),
        ("2", "int"),
        ("4", "tinyint"),
        ("decimal(10,2)", "decimal(10,2)"),
        ("  int  ", "int"),
        ("99", "99"),  # out of range, treated as a typed type
    ],
)
def test_decide(answer, expected):
    options = schema_review.CANDIDATES["bigint"]
    assert schema_review._decide(answer, options, "bigint") == expected


def test_candidates_offer_narrower_integer_types():
    assert "int" in schema_review.CANDIDATES["bigint"]
    assert schema_review.CANDIDATES["bigint"][0] == "bigint"


def _fake_df():
    fields = [
        SimpleNamespace(name="customer_id", dataType=LongType(), nullable=True),
        SimpleNamespace(name="email", dataType=StringType(), nullable=True),
        SimpleNamespace(name="join_date", dataType=TimestampType(), nullable=False),
    ]
    return SimpleNamespace(schema=SimpleNamespace(fields=fields))


def test_review_schema_returns_plan(monkeypatch):
    stats = {
        "customer_id": {"type": "bigint", "nulls": 0, "min": 1, "max": 500, "samples": ["1"]},
        "email": {"type": "string", "nulls": 2, "minlen": 11, "maxlen": 28, "samples": ["a@b.com"]},
    }
    monkeypatch.setattr(schema_review, "describe_columns", lambda df, **kw: stats)

    answers = iter(["2", "", ""])
    plan = schema_review.review_schema(_fake_df(), input_fn=lambda _: next(answers))

    assert isinstance(plan, schema_review.SchemaPlan)
    assert {c.name: c.target_type for c in plan.columns} == {
        "customer_id": "int",
        "email": "string",
        "join_date": "timestamp",
    }


def test_apply_casts_skips_skip(monkeypatch):
    calls = []

    class FakeDF:
        def withColumn(self, name, col):
            calls.append(name)
            return self

    # F.col needs an active SparkContext, which these unit tests do not start.
    class FakeCol:
        def cast(self, target):
            return self

    monkeypatch.setattr(schema_review.F, "col", lambda name: FakeCol())

    schema_review.apply_casts(FakeDF(), {"a": "int", "b": "skip", "c": None})
    assert calls == ["a"]


@pytest.mark.parametrize(
    ("type_str", "expected"),
    [
        ("int", IntegerType()),
        ("bigint", LongType()),
        ("decimal(10,2)", DecimalType(10, 2)),
        ("  TIMESTAMP ", TimestampType()),
    ],
)
def test_parse_type(type_str, expected):
    assert schema_review._parse_type(type_str) == expected


def test_parse_type_rejects_unknown():
    with pytest.raises(ValueError, match="Unsupported type"):
        schema_review._parse_type("money")


def test_to_struct_applies_decisions_and_keeps_the_rest():
    struct = schema_review.to_struct(_fake_df(), {"customer_id": "int", "email": "skip"})

    assert isinstance(struct, StructType)
    assert struct.simpleString() == "struct<customer_id:int,email:string,join_date:timestamp>"
    # Option B: every field is nullable, whatever the source said.
    assert struct["join_date"].nullable is True


def test_plan_captures_source_types_and_nullability():
    plan = schema_review.SchemaPlan.from_df(_fake_df(), {"customer_id": "int"})

    assert [c.name for c in plan.columns] == ["customer_id", "email", "join_date"]
    assert plan.columns[0] == schema_review.ColumnSpec("customer_id", "bigint", True, "int")
    assert plan.columns[2].nullable is False


def test_plan_apply_casts_only_changed_columns(monkeypatch):
    calls = []

    class FakeDF:
        columns = ["customer_id", "email", "join_date"]

        def withColumn(self, name, col):
            calls.append(name)
            return self

    class FakeCol:
        def cast(self, target):
            return self

    monkeypatch.setattr(schema_review.F, "col", lambda name: FakeCol())

    plan = schema_review.SchemaPlan.from_df(_fake_df(), {"customer_id": "int", "email": "string"})
    plan.apply(FakeDF())

    assert calls == ["customer_id"]  # email and join_date are unchanged


def test_plan_apply_rejects_missing_columns():
    class FakeDF:
        columns = ["customer_id"]

    plan = schema_review.SchemaPlan.from_df(_fake_df(), {})
    with pytest.raises(ValueError, match="missing columns"):
        plan.apply(FakeDF())


def test_plan_save_writes_json(tmp_path):
    plan = schema_review.SchemaPlan.from_df(_fake_df(), {"customer_id": "int"})
    path = tmp_path / "customers.json"

    plan.save(path)

    assert StructType.fromJson(json.loads(path.read_text())).simpleString() == (
        "struct<customer_id:int,email:string,join_date:timestamp>"
    )


def test_to_ddl():
    ddl = schema_review.to_ddl(_fake_df(), {"customer_id": "int"})
    assert ddl == "customer_id int, email string, join_date timestamp"


def test_to_json_round_trips():
    text = schema_review.to_json(_fake_df(), {"customer_id": "int"})

    assert '"customer_id"' in text
    assert StructType.fromJson(json.loads(text)).simpleString() == (
        "struct<customer_id:int,email:string,join_date:timestamp>"
    )
