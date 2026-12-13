"""Tests for the pure parts of dbpractice.schema_review (no Spark session needed)."""

from types import SimpleNamespace

import pytest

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
        SimpleNamespace(
            name="customer_id", dataType=SimpleNamespace(simpleString=lambda: "bigint")
        ),
        SimpleNamespace(name="email", dataType=SimpleNamespace(simpleString=lambda: "string")),
    ]
    return SimpleNamespace(schema=SimpleNamespace(fields=fields))


def test_review_schema_returns_decisions(monkeypatch):
    stats = {
        "customer_id": {"type": "bigint", "nulls": 0, "min": 1, "max": 500, "samples": ["1"]},
        "email": {"type": "string", "nulls": 2, "minlen": 11, "maxlen": 28, "samples": ["a@b.com"]},
    }
    monkeypatch.setattr(schema_review, "describe_columns", lambda df, **kw: stats)

    answers = iter(["2", ""])
    decisions = schema_review.review_schema(_fake_df(), input_fn=lambda _: next(answers))

    assert decisions == {"customer_id": "int", "email": "string"}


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
