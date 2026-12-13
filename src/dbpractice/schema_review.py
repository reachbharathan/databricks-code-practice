"""Interactive schema review for PySpark DataFrames.

The helper shows each column's stored type next to cheap stats (nulls, min/max,
length bounds, sample values), then asks whether to keep the type or change it.
It knows nothing about any specific catalog, table or path, so it works on any
DataFrame.

Usage from a Databricks notebook in a Git folder:

    import sys

    notebook_path = (
        dbutils.notebook.entry_point.getDbutils()
        .notebook().getContext().notebookPath().get()
    )
    sys.path.append("/Workspace" + notebook_path.split("/notebooks/")[0] + "/src")

    from dbpractice.schema_review import review_schema

    df = spark.read.format("delta").load("/Volumes/apparel_store/00_landing/streaming/customers/")
    plan = review_schema(df)
    plan.to_ddl()          # "customer_id int, email string, ..."
    plan.to_json()         # JSON schema string
    df_typed = plan.apply(df)

Interactive review is for exploration only: a scheduled job or pipeline cannot
answer prompts, so the final code must hardcode the chosen types.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from pyspark.sql import DataFrame
from pyspark.sql import functions as F
from pyspark.sql.types import (
    ArrayType,
    BinaryType,
    BooleanType,
    ByteType,
    DataType,
    DateType,
    DecimalType,
    DoubleType,
    FloatType,
    IntegerType,
    LongType,
    MapType,
    NumericType,
    ShortType,
    StringType,
    StructField,
    StructType,
    TimestampType,
)

# Plausible alternatives per stored type. The first entry is the default.
CANDIDATES = {
    "bigint": ["bigint", "int", "smallint", "tinyint", "decimal(10,2)"],
    "int": ["int", "bigint", "smallint", "tinyint"],
    "smallint": ["smallint", "int", "bigint"],
    "tinyint": ["tinyint", "smallint", "int"],
    "double": ["double", "float", "decimal(10,2)"],
    "float": ["float", "double", "decimal(10,2)"],
    "decimal(10,2)": ["decimal(10,2)", "double"],
    "string": ["string"],
    "timestamp": ["timestamp", "date"],
    "date": ["date", "timestamp"],
    "boolean": ["boolean"],
}

INT_MAX = 2**31 - 1

_SIMPLE_TYPES = {
    "bigint": LongType,
    "long": LongType,
    "int": IntegerType,
    "integer": IntegerType,
    "smallint": ShortType,
    "short": ShortType,
    "tinyint": ByteType,
    "byte": ByteType,
    "double": DoubleType,
    "float": FloatType,
    "string": StringType,
    "timestamp": TimestampType,
    "date": DateType,
    "boolean": BooleanType,
}

_DECIMAL_RE = re.compile(r"^decimal\(\s*(\d+)\s*,\s*(\d+)\s*\)$")


def _parse_type(type_str: str) -> DataType:
    """Turn a type name such as ``int`` or ``decimal(10,2)`` into a DataType.

    Built from a mapping rather than ``StructType.fromDDL``, which needs an
    active Spark session.
    """
    key = type_str.strip().lower()
    if key in _SIMPLE_TYPES:
        return _SIMPLE_TYPES[key]()
    match = _DECIMAL_RE.match(key)
    if match:
        return DecimalType(int(match.group(1)), int(match.group(2)))
    raise ValueError(
        f"Unsupported type {type_str!r}. Use one of {sorted(_SIMPLE_TYPES)} or decimal(p,s)."
    )


def _decide(answer: str, options: list[str], inferred: str) -> str:
    """Map one prompt answer to a target type.

    Empty answer keeps the inferred type, a number picks an alternative, and
    anything else is taken as a type the user typed.
    """
    answer = (answer or "").strip()
    if not answer:
        return inferred
    if answer.isdigit() and 1 <= int(answer) <= len(options):
        return options[int(answer) - 1]
    return answer


def _stats_exprs(df: DataFrame) -> list:
    """One aggregation expression list covering every column, so it is one job."""
    exprs = []
    for field in df.schema.fields:
        name, dtype = field.name, field.dataType
        exprs.append(F.sum(F.col(name).isNull().cast("int")).alias(f"{name}__nulls"))
        if isinstance(dtype, (NumericType, TimestampType, DateType)):
            exprs += [
                F.min(F.col(name)).alias(f"{name}__min"),
                F.max(F.col(name)).alias(f"{name}__max"),
            ]
        elif isinstance(dtype, StringType):
            exprs += [
                F.min(F.length(F.col(name))).alias(f"{name}__minlen"),
                F.max(F.length(F.col(name))).alias(f"{name}__maxlen"),
            ]
        elif isinstance(dtype, BooleanType):
            exprs.append(F.sum(F.col(name).cast("int")).alias(f"{name}__trues"))
        elif isinstance(dtype, (ArrayType, MapType)):
            exprs.append(F.max(F.size(F.col(name))).alias(f"{name}__maxsize"))
        elif isinstance(dtype, BinaryType):
            exprs.append(F.max(F.length(F.col(name))).alias(f"{name}__maxsize"))
    return exprs


def describe_columns(df: DataFrame, sample_rows: int = 200, n_samples: int = 5) -> dict[str, dict]:
    """Return per-column stats: type, nulls, min/max or length bounds, samples.

    Runs two Spark jobs regardless of column count: one aggregation for the
    stats, one small limit for the sample values.
    """
    exprs = _stats_exprs(df)
    if not exprs:
        return {}

    stats = df.agg(*exprs).collect()[0].asDict()
    sample = df.limit(sample_rows).toPandas()

    out = {}
    for field in df.schema.fields:
        name = field.name
        info = {"type": field.dataType.simpleString(), "nulls": stats.get(f"{name}__nulls")}
        for key in ("min", "max", "minlen", "maxlen", "trues", "maxsize"):
            value = stats.get(f"{name}__{key}")
            if value is not None:
                info[key] = value
        if name in sample.columns:
            try:
                values = sample[name].dropna().unique()[:n_samples]
                info["samples"] = [str(value)[:40] for value in values]
            except TypeError:  # unhashable values, such as arrays or maps
                pass
        out[name] = info
    return out


def review_schema(
    df: DataFrame,
    candidates: dict[str, list[str]] | None = None,
    input_fn=input,
    sample_rows: int = 200,
    n_samples: int = 5,
) -> SchemaPlan:
    """Ask, column by column, whether the stored type is right.

    Returns a :class:`SchemaPlan` holding column order, source types and the
    chosen target types.
    """
    candidates = CANDIDATES if candidates is None else candidates
    stats = describe_columns(df, sample_rows=sample_rows, n_samples=n_samples)
    decisions = {}

    for field in df.schema.fields:
        name = field.name
        inferred = field.dataType.simpleString()
        info = stats.get(name, {})

        bits = [f"nulls={info.get('nulls')}"]
        if "min" in info:
            bits.append(f"min={info['min']} max={info['max']}")
        if "minlen" in info:
            bits.append(f"len={info['minlen']}..{info['maxlen']}")
        if "trues" in info:
            bits.append(f"trues={info['trues']}")
        if "maxsize" in info:
            bits.append(f"maxsize={info['maxsize']}")

        print(f"\n{name}  [{inferred}]  " + "  ".join(bits))
        if "samples" in info:
            print(f"  samples: {info['samples']}")
        if inferred == "bigint" and info.get("max") is not None and abs(info["max"]) <= INT_MAX:
            print("  hint: max fits in int")

        options = candidates.get(inferred, [inferred])
        for index, option in enumerate(options, 1):
            print(f"  {index}. {option}" + ("  (default)" if index == 1 else ""))

        answer = input_fn("  Enter=default, number=alternative, or type a type: ")
        decisions[name] = _decide(answer, options, inferred)

    print("\nDecisions:")
    for name, target in decisions.items():
        print(f"  {name}: {target}")
    return SchemaPlan.from_df(df, decisions)


def apply_casts(df: DataFrame, decisions: dict[str, str]) -> DataFrame:
    """Cast each column in ``decisions`` to its chosen type."""
    for name, target in decisions.items():
        if target and target.lower() != "skip":
            df = df.withColumn(name, F.col(name).cast(target))
    return df


def _target_type(field: StructField, decisions: dict[str, str]) -> str:
    """Chosen type for a column, or its stored type when it was skipped."""
    target = decisions.get(field.name)
    if target and target.strip().lower() != "skip":
        return target.strip()
    return field.dataType.simpleString()


@dataclass(frozen=True)
class ColumnSpec:
    """One reviewed column: its stored type and the chosen target type."""

    name: str
    source_type: str
    nullable: bool
    target_type: str


@dataclass(frozen=True)
class SchemaPlan:
    """A reviewed schema, self-contained so the exports need no DataFrame.

    It holds column order, each column's stored type, its nullability and the
    chosen target type. ``to_struct`` marks every field nullable, which is the
    permissive choice for a read schema; enforce NOT NULL with expectations or
    table constraints instead.
    """

    columns: list[ColumnSpec]

    @classmethod
    def from_df(cls, df: DataFrame, decisions: dict[str, str]) -> SchemaPlan:
        """Capture a DataFrame's schema plus the chosen target types."""
        return cls(
            [
                ColumnSpec(
                    name=field.name,
                    source_type=field.dataType.simpleString(),
                    nullable=field.nullable,
                    target_type=_target_type(field, decisions),
                )
                for field in df.schema.fields
            ]
        )

    def to_struct(self) -> StructType:
        """StructType for ``spark.read.schema(...)``; every field is nullable."""
        return StructType(
            [
                StructField(column.name, _parse_type(column.target_type), True)
                for column in self.columns
            ]
        )

    def to_ddl(self) -> str:
        """DDL string such as ``"customer_id int, email string"``."""
        return ", ".join(f"{column.name} {column.target_type}" for column in self.columns)

    def to_json(self, indent: int | None = 2) -> str:
        """JSON schema string. Read it back with ``StructType.fromJson``."""
        return json.dumps(json.loads(self.to_struct().json()), indent=indent)

    def apply(self, df: DataFrame) -> DataFrame:
        """Cast the columns whose target type differs from the stored type."""
        missing = [column.name for column in self.columns if column.name not in df.columns]
        if missing:
            raise ValueError(f"DataFrame is missing columns: {missing}")
        for column in self.columns:
            if column.target_type != column.source_type:
                df = df.withColumn(column.name, F.col(column.name).cast(column.target_type))
        return df

    def save(self, path: str | Path) -> None:
        """Write the JSON schema to a file."""
        Path(path).write_text(self.to_json())


def to_struct(df: DataFrame, decisions: dict[str, str]) -> StructType:
    """StructType from a DataFrame and decisions. See :meth:`SchemaPlan.to_struct`."""
    return SchemaPlan.from_df(df, decisions).to_struct()


def to_ddl(df: DataFrame, decisions: dict[str, str]) -> str:
    """DDL string from a DataFrame and decisions. See :meth:`SchemaPlan.to_ddl`."""
    return SchemaPlan.from_df(df, decisions).to_ddl()


def to_json(df: DataFrame, decisions: dict[str, str], indent: int | None = 2) -> str:
    """JSON schema from a DataFrame and decisions. See :meth:`SchemaPlan.to_json`."""
    return SchemaPlan.from_df(df, decisions).to_json(indent=indent)
