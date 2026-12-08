
"""Phase 7: read-only interactive multi-column chart endpoints."""

from typing import Callable, Literal

import numpy as np
import pandas as pd
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field


class ChartFilter(BaseModel):
    column: str
    values: list[str] = Field(default_factory=list, max_length=100)


class ChartRequest(BaseModel):
    chart_type: Literal[
        "bar", "line", "area", "scatter", "pie", "histogram"
    ] = "bar"
    x: str
    y: list[str] = Field(default_factory=list, max_length=8)
    aggregation: Literal[
        "sum", "mean", "count", "min", "max"
    ] = "sum"
    filters: list[ChartFilter] = Field(
        default_factory=list, max_length=5
    )
    top_n: int = Field(default=30, ge=2, le=100)
    bins: int = Field(default=20, ge=5, le=60)


def make_chart_router(load_dataset: Callable):
    router = APIRouter(
        prefix="/chart-builder",
        tags=["Phase 7: Multi-Column Charts"]
    )

    def get_df(dataset_id: str):
        result = load_dataset(dataset_id)
        df = result[0] if isinstance(result, tuple) else result

        if not isinstance(df, pd.DataFrame):
            raise HTTPException(
                500, "Dataset loader did not return a DataFrame"
            )

        if df.empty:
            raise HTTPException(400, "Dataset is empty")

        return df

    def kind(series):
        if pd.api.types.is_datetime64_any_dtype(series):
            return "date"

        if (
            pd.api.types.is_numeric_dtype(series)
            and not pd.api.types.is_bool_dtype(series)
        ):
            return "numeric"

        return "categorical"

    def clean_number(value):
        if pd.isna(value) or not np.isfinite(float(value)):
            return None
        return float(value)

    @router.get("/{dataset_id}/columns")
    def columns(dataset_id: str):
        df = get_df(dataset_id)

        return {
            "rows": len(df),
            "columns": [
                {
                    "name": str(column),
                    "type": kind(df[column]),
                    "missing": int(df[column].isna().sum()),
                    "unique": int(
                        df[column].nunique(dropna=True)
                    ),
                }
                for column in df.columns
            ],
        }

    @router.post("/{dataset_id}/generate")
    def generate(dataset_id: str, req: ChartRequest):
        df = get_df(dataset_id)

        if req.x not in df.columns:
            raise HTTPException(
                400, "X-axis column not found"
            )

        if len(set(req.y)) != len(req.y):
            raise HTTPException(
                400, "Duplicate Y-axis columns are not allowed"
            )

        if any(column not in df.columns for column in req.y):
            raise HTTPException(
                400, "One or more Y-axis columns were not found"
            )

        if req.x in req.y:
            raise HTTPException(
                400, "Choose different X and Y columns"
            )

        if req.chart_type != "histogram" and not req.y:
            raise HTTPException(
                400, "Select at least one Y-axis column"
            )

        if req.chart_type in ("scatter", "pie") and len(req.y) != 1:
            raise HTTPException(
                400,
                "Scatter and pie charts require exactly one Y column"
            )

        if (
            req.chart_type == "histogram"
            and kind(df[req.x]) != "numeric"
        ):
            raise HTTPException(
                400, "Histogram X-axis must be numeric"
            )

        if (
            req.chart_type == "scatter"
            and kind(df[req.x]) != "numeric"
        ):
            raise HTTPException(
                400, "Scatter X-axis must be numeric"
            )

        if any(kind(df[column]) != "numeric" for column in req.y):
            raise HTTPException(
                400, "Y-axis columns must be numeric"
            )

        # Apply optional filters.
        for chart_filter in req.filters:
            if chart_filter.column not in df.columns:
                raise HTTPException(
                    400,
                    f"Unknown filter column: {chart_filter.column}"
                )

            if chart_filter.values:
                df = df.loc[
                    df[chart_filter.column]
                    .astype("string")
                    .isin(chart_filter.values)
                ]

        if df.empty:
            return {
                "data": [],
                "series": req.y,
                "rows_used": 0,
                "note": "No rows match your filters",
            }

        # Histogram: distribution of one numeric column.
        if req.chart_type == "histogram":
            values = (
                pd.to_numeric(df[req.x], errors="coerce")
                .replace([np.inf, -np.inf], np.nan)
                .dropna()
            )

            if values.empty:
                raise HTTPException(
                    400, "No numeric values for histogram"
                )

            counts, edges = np.histogram(
                values.to_numpy(),
                bins=req.bins
            )

            data = [
                {
                    "name": (
                        f"{edges[i]:.3g}–{edges[i + 1]:.3g}"
                    ),
                    "count": int(counts[i]),
                }
                for i in range(len(counts))
            ]

            return {
                "data": data,
                "series": ["count"],
                "rows_used": len(df),
                "note": "Histogram counts",
            }

        # Scatter: relationship between two numeric columns.
        if req.chart_type == "scatter":
            subset = (
                df[[req.x, req.y[0]]]
                .replace([np.inf, -np.inf], np.nan)
                .dropna()
                .head(2000)
            )

            data = [
                {
                    "name": str(index + 1),
                    req.x: clean_number(row[req.x]),
                    req.y[0]: clean_number(row[req.y[0]]),
                }
                for index, (_, row) in enumerate(
                    subset.iterrows()
                )
            ]

            return {
                "data": data,
                "series": req.y,
                "rows_used": len(subset),
                "note": (
                    "First 2,000 complete points maximum; "
                    "no aggregation"
                ),
            }

        # Bar, line, area and pie: group by X column.
        work = df[[req.x] + req.y].copy()

        for column in req.y:
            work[column] = (
                pd.to_numeric(
                    work[column],
                    errors="coerce"
                )
                .replace([np.inf, -np.inf], np.nan)
            )

        x_type = kind(df[req.x])

        if x_type == "date":
            work[req.x] = (
                pd.to_datetime(
                    work[req.x],
                    errors="coerce"
                )
                .dt.strftime("%Y-%m-%d")
            )
        else:
            work[req.x] = (
                work[req.x]
                .astype("string")
                .fillna("(Missing)")
            )

        groups = work.groupby(
            req.x,
            dropna=False,
            sort=False
        )[req.y]

        if req.aggregation == "count":
            aggregated = groups.count()
        else:
            aggregated = getattr(
                groups,
                req.aggregation
            )()

        aggregated = aggregated.reset_index()

        if (
            x_type == "date"
            or (
                req.chart_type in ("line", "area")
                and x_type == "numeric"
            )
        ):
            aggregated = aggregated.sort_values(req.x)
        else:
            aggregated = aggregated.sort_values(
                req.y[0],
                ascending=False,
                na_position="last"
            )

        aggregated = aggregated.head(req.top_n)

        data = []

        for _, row in aggregated.iterrows():
            item = {
                "name": (
                    str(row[req.x])
                    if pd.notna(row[req.x])
                    else "(Missing)"
                )
            }

            for column in req.y:
                item[column] = clean_number(
                    row[column]
                )

            data.append(item)

        return {
            "data": data,
            "series": req.y,
            "rows_used": len(df),
            "note": (
                f"{req.aggregation} grouped by {req.x}; "
                f"showing up to {req.top_n} groups"
            ),
        }

    return router
