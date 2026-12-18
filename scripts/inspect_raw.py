"""Look inside a raw building file before trusting any statistic computed from it.

Usage: python scripts/inspect_raw.py data/raw/LU00.gpkg [--layer NAME]

Prints, without loading geometries: the columns, the share of missing values, the values of
the categorical and provenance columns (`type`, `subtype`, `*_source`), and the most frequent
values of the numeric attributes. Many identical values are the signature of default or imputed
attributes.
"""

from __future__ import annotations

import argparse

import geopandas as gpd
import pandas as pd

NUMERIC = ("height", "floors", "construction_year", "age")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("path")
    parser.add_argument("--layer", default=None)
    args = parser.parse_args()

    df = gpd.read_file(args.path, layer=args.layer, ignore_geometry=True, engine="pyogrio")
    print(f"{len(df):,} rows, {df.shape[1]} columns\n")
    print("Missing values (share of rows):")
    print(df.isna().mean().sort_values(ascending=False).map("{:.1%}".format).to_string(), "\n")

    for col in df.columns:
        is_text = df[col].dtype == object or str(df[col].dtype) in ("string", "str")
        if is_text and df[col].nunique(dropna=False) <= 30:
            print(f"Values of {col!r}:")
            print(df[col].value_counts(dropna=False).head(8).to_string(), "\n")

    for col in NUMERIC:
        if col in df.columns and pd.api.types.is_numeric_dtype(df[col]):
            top = df[col].value_counts(normalize=True, dropna=True).head(3)
            shares = ", ".join(f"{v:g} ({s:.1%})" for v, s in top.items())
            print(f"Most frequent values of {col!r}: {shares}")
            print(
                f"  zeros: {(df[col] == 0).sum():,} | min {df[col].min():g} | max {df[col].max():g}"
            )


if __name__ == "__main__":
    main()
