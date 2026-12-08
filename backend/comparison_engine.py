import io
import numpy as np
import pandas as pd

from scipy.stats import ks_2samp
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel


class ComparisonRequest(BaseModel):
    baseline_id: str
    comparison_id: str


def make_comparison_router(load_dataset):

    router = APIRouter(
        prefix="/comparison",
        tags=["Dataset Comparison"]
    )

    def percentage_change(old, new):
        if old == 0:
            return None

        return round(
            ((new - old) / abs(old)) * 100, 2
        )

    def quality(df):

        rows, columns = df.shape
        missing = int(df.isna().sum().sum())
        total = rows * columns

        return {
            "rows": rows,
            "columns": columns,
            "missing_cells": missing,
            "duplicates": int(df.duplicated().sum()),
            "completeness": round(
                (1 - missing / total) * 100, 2
            ) if total else 0
        }

    def compare_datasets(request):

        if request.baseline_id == request.comparison_id:
            raise HTTPException(
                400,
                "Please select two different datasets."
            )

        df1, meta1 = load_dataset(
            request.baseline_id
        )

        df2, meta2 = load_dataset(
            request.comparison_id
        )

        q1 = quality(df1)
        q2 = quality(df2)

        common = [
            c for c in df1.columns
            if c in df2.columns
        ]

        added = [
            str(c) for c in df2.columns
            if c not in df1.columns
        ]

        removed = [
            str(c) for c in df1.columns
            if c not in df2.columns
        ]

        statistics = []
        insights = []
        recommendations = []

        for column in common:

            if not (
                pd.api.types.is_numeric_dtype(df1[column])
                and
                pd.api.types.is_numeric_dtype(df2[column])
            ):
                continue

            a = df1[column].replace(
                [np.inf, -np.inf], np.nan
            ).dropna()

            b = df2[column].replace(
                [np.inf, -np.inf], np.nan
            ).dropna()

            if a.empty or b.empty:
                continue

            mean_a = float(a.mean())
            mean_b = float(b.mean())

            sum_a = float(a.sum())
            sum_b = float(b.sum())

            growth = percentage_change(
                mean_a, mean_b
            )

            drift = ks_2samp(a, b)

            statistics.append({
                "column": str(column),
                "baseline_mean": round(mean_a, 2),
                "comparison_mean": round(mean_b, 2),
                "baseline_sum": round(sum_a, 2),
                "comparison_sum": round(sum_b, 2),
                "baseline_median": round(
                    float(a.median()), 2
                ),
                "comparison_median": round(
                    float(b.median()), 2
                ),
                "baseline_std": round(
                    float(a.std(ddof=0)), 2
                ),
                "comparison_std": round(
                    float(b.std(ddof=0)), 2
                ),
                "mean_change": growth,
                "sum_change": percentage_change(
                    sum_a, sum_b
                ),
                "drift_score": round(
                    float(drift.statistic), 4
                ),
                "p_value": float(drift.pvalue),
                "drift_detected": bool(
                    drift.pvalue < 0.05
                )
            })

            if growth is not None and abs(growth) >= 10:

                direction = (
                    "increased" if growth > 0
                    else "decreased"
                )

                insights.append(
                    f"{column}: average value "
                    f"{direction} by {abs(growth)}%."
                )

            if drift.pvalue < 0.05:
                recommendations.append(
                    f"Investigate the distribution "
                    f"change in {column}."
                )

        if q2["completeness"] > q1["completeness"]:
            insights.append(
                "Dataset completeness has improved."
            )

        elif q2["completeness"] < q1["completeness"]:
            recommendations.append(
                "Review missing values in the "
                "comparison dataset."
            )

        if added:
            insights.append(
                f"{len(added)} new columns detected."
            )

        if removed:
            recommendations.append(
                "Review removed columns before "
                "comparing business performance."
            )

        if not insights:
            insights.append(
                "No major changes detected by the "
                "current comparison rules."
            )

        return {
            "baseline_name": meta1["filename"],
            "comparison_name": meta2["filename"],
            "baseline_quality": q1,
            "comparison_quality": q2,
            "row_growth": percentage_change(
                q1["rows"], q2["rows"]
            ),
            "common_columns": [
                str(c) for c in common
            ],
            "added_columns": added,
            "removed_columns": removed,
            "statistics": statistics,
            "insights": insights,
            "recommendations": recommendations
        }

    @router.post("/analyze")
    def analyze(request: ComparisonRequest):
        return compare_datasets(request)

    @router.post("/export")
    def export(request: ComparisonRequest):

        result = compare_datasets(request)

        buffer = io.BytesIO()

        with pd.ExcelWriter(
            buffer,
            engine="openpyxl"
        ) as writer:

            pd.DataFrame([
                {
                    "Dataset": result["baseline_name"],
                    **result["baseline_quality"]
                },
                {
                    "Dataset": result["comparison_name"],
                    **result["comparison_quality"]
                }
            ]).to_excel(
                writer,
                sheet_name="Data Quality",
                index=False
            )

            pd.DataFrame(
                result["statistics"]
            ).to_excel(
                writer,
                sheet_name="Statistics",
                index=False
            )

            pd.DataFrame({
                "Common Columns":
                    pd.Series(result["common_columns"]),
                "Added Columns":
                    pd.Series(result["added_columns"]),
                "Removed Columns":
                    pd.Series(result["removed_columns"])
            }).to_excel(
                writer,
                sheet_name="Schema Changes",
                index=False
            )

            pd.DataFrame({
                "Insights": result["insights"]
            }).to_excel(
                writer,
                sheet_name="Insights",
                index=False
            )

            pd.DataFrame({
                "Recommendations":
                    result["recommendations"]
            }).to_excel(
                writer,
                sheet_name="Recommendations",
                index=False
            )

            # Prevent spreadsheet formula injection.
            for sheet in writer.book.worksheets:
                for row in sheet.iter_rows():
                    for cell in row:
                        if cell.data_type == "f":
                            cell.data_type = "s"

        buffer.seek(0)

        return StreamingResponse(
            buffer,
            media_type=(
                "application/vnd.openxmlformats-"
                "officedocument.spreadsheetml.sheet"
            ),
            headers={
                "Content-Disposition":
                    "attachment; filename=comparison.xlsx"
            }
        )

    return router