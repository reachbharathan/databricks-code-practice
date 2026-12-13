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

    from dbpractice.schema_review import apply_casts, review_schema

    df = spark.read.format("delta").load("/Volumes/apparel_store/00_landing/streaming/customers/")
    decisions = review_schema(df)
    df_typed = apply_casts(df, decisions)

Interactive review is for exploration only: a scheduled job or pipeline cannot
answer prompts, so the final code must hardcode the chosen types.
"""

from pyspark.sql import DataFrame
from pyspark.sql import functions as F
from pyspark.sql.types import (
    ArrayType,
    BinaryType,
    BooleanType,
    DateType,
    MapType,
    NumericType,
    StringType,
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
) -> dict[str, str]:
    """Ask, column by column, whether the stored type is right.

    Returns ``{column: target_type}`` for :func:`apply_casts`.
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
    return decisions


def apply_casts(df: DataFrame, decisions: dict[str, str]) -> DataFrame:
    """Cast each column in ``decisions`` to its chosen type."""
    for name, target in decisions.items():
        if target and target.lower() != "skip":
            df = df.withColumn(name, F.col(name).cast(target))
    return df
