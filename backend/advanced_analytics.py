
import io
import json


import numpy as np
import pandas as pd
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
)


class FilterRule(BaseModel):
    column: str
    operator: str = "eq"
    value: str = ""


class AnalyticsRequest(BaseModel):
    filters: list[FilterRule] = Field(default_factory=list)
    x: str | None = None
    y: str | None = None
    date_column: str | None = None
    value_column: str | None = None
    frequency: str = "month"
    aggregation: str = "count"
    max_points: int = Field(default=1000, ge=1, le=5000)

def create_analytics_router(secure_load_dataset):

    router = APIRouter(
        prefix="/analytics",
        tags=["Advanced Analytics"]
    )

    def load_dataset(dataset_id):

        df, metadata = secure_load_dataset(
            dataset_id
        )

        return df

    def validate_column(df, column):
        if column not in df.columns:
            raise HTTPException(
                400, f"Unknown column: {column}"
            )

    def apply_filters(df, rules):
        if len(rules) > 10:
            raise HTTPException(400, "Maximum 10 filters")

        result = df

        for rule in rules:
            validate_column(result, rule.column)
            series = result[rule.column]
            op = rule.operator
            value = rule.value

            if op == "is_null":
                mask = series.isna()

            elif op == "not_null":
                mask = series.notna()

            elif op == "contains":
                mask = series.astype("string").str.contains(
                    value, case=False, regex=False, na=False
                )

            elif op in ("eq", "ne"):
                if pd.api.types.is_numeric_dtype(series):
                    try:
                        target = float(value)
                    except ValueError:
                        raise HTTPException(
                            400, "Numeric filter requires a number"
                        )
                    mask = (
                        pd.to_numeric(series, errors="coerce")
                        == target
                    )
                else:
                    mask = series.astype("string") == value

                if op == "ne":
                    mask = ~mask

            elif op in ("gt", "gte", "lt", "lte"):
                numeric = pd.to_numeric(series, errors="coerce")

                try:
                    target = float(value)
                except ValueError:
                    raise HTTPException(
                        400, "Comparison requires a number"
                    )

                if numeric.notna().sum() == 0:
                    raise HTTPException(
                        400, f"{rule.column} is not numeric"
                    )

                comparisons = {
                    "gt": numeric > target,
                    "gte": numeric >= target,
                    "lt": numeric < target,
                    "lte": numeric <= target
                }
                mask = comparisons[op]

            else:
                raise HTTPException(
                    400, f"Unsupported operator: {op}"
                )

            result = result.loc[mask.fillna(False)]

        return result.copy()

    def clean_json(df):
        records = df.replace(
            [np.inf, -np.inf], np.nan
        ).astype(object)

        records = records.where(pd.notna(records), None)

        for column in records.columns:
            records[column] = records[column].map(
                lambda v: v.isoformat()
                if isinstance(v, (pd.Timestamp, pd.Timedelta))
                else v.item()
                if isinstance(v, np.generic)
                else v
            )

        return records.to_dict(orient="records")

    def get_summary(df):
        numeric = df.select_dtypes(include="number")
        total_cells = df.shape[0] * df.shape[1]
        missing = int(df.isna().sum().sum())

        return {
            "rows": len(df),
            "columns": len(df.columns),
            "missing_cells": missing,
            "duplicate_rows": int(df.duplicated().sum()),
            "completeness": round(
                100 * (total_cells - missing) / total_cells, 2
            ) if total_cells else 0,
            "numeric_columns": numeric.columns.tolist(),
            "all_columns": df.columns.tolist()
        }

    @router.post("/{dataset_id}/summary")
    def summary(dataset_id: str, request: AnalyticsRequest):
        df = apply_filters(
            load_dataset(dataset_id), request.filters
        )
        return get_summary(df)

    @router.post("/{dataset_id}/preview")
    def preview(
        dataset_id: str,
        request: AnalyticsRequest,
        page: int = Query(default=1, ge=1),
        page_size: int = Query(default=20, ge=1, le=100)
    ):
        df = apply_filters(
            load_dataset(dataset_id), request.filters
        )

        start = (page - 1) * page_size

        return {
            "total_rows": len(df),
            "page": page,
            "page_size": page_size,
            "columns": df.columns.tolist(),
            "rows": clean_json(
                df.iloc[start:start + page_size]
            )
        }

    @router.post("/{dataset_id}/correlation")
    def correlation(dataset_id: str, request: AnalyticsRequest):
        df = apply_filters(
            load_dataset(dataset_id), request.filters
        )

        numeric = df.select_dtypes(include="number")

        if numeric.shape[1] < 2:
            return {"columns": [], "matrix": []}

        numeric = numeric.iloc[:, :30]
        matrix = numeric.corr(method="pearson")

        return {
            "columns": matrix.columns.tolist(),
            "matrix": [
                [
                    None if pd.isna(value)
                    else round(float(value), 3)
                    for value in row
                ]
                for row in matrix.to_numpy()
            ]
        }

    @router.post("/{dataset_id}/scatter")
    def scatter(dataset_id: str, request: AnalyticsRequest):
        df = apply_filters(
            load_dataset(dataset_id), request.filters
        )

        if not request.x or not request.y:
            raise HTTPException(
                400, "Select X and Y columns"
            )

        validate_column(df, request.x)
        validate_column(df, request.y)

        points = pd.DataFrame({
            "x": pd.to_numeric(
                df[request.x], errors="coerce"
            ),
            "y": pd.to_numeric(
                df[request.y], errors="coerce"
            )
        }).replace([np.inf, -np.inf], np.nan).dropna()

        original_count = len(points)

        if len(points) > request.max_points:
            points = points.sample(
                n=request.max_points,
                random_state=42
            )

        return {
            "points": clean_json(points),
            "total_valid_points": original_count,
            "displayed_points": len(points),
            "sampled": original_count > len(points)
        }

    @router.post("/{dataset_id}/timeseries")
    def timeseries(dataset_id: str, request: AnalyticsRequest):
        df = apply_filters(
            load_dataset(dataset_id), request.filters
        )

        date_col = request.date_column
        if not date_col:
            raise HTTPException(
                400, "Select a date column"
            )

        validate_column(df, date_col)

        dates = pd.to_datetime(
            df[date_col], errors="coerce", utc=True
        )

        frequency_map = {
            "day": "D",
            "week": "W",
            "month": "MS"
        }

        if request.frequency not in frequency_map:
            raise HTTPException(
                400, "Invalid frequency"
            )

        working = pd.DataFrame({
            "date": dates
        }).dropna(subset=["date"])

        if request.aggregation == "count":
            working["value"] = 1

        else:
            if not request.value_column:
                raise HTTPException(
                    400, "Select a numeric value column"
                )

            validate_column(df, request.value_column)

            working["value"] = pd.to_numeric(
                df[request.value_column], errors="coerce"
            )

        if request.aggregation not in (
            "count", "sum", "mean"
        ):
            raise HTTPException(
                400, "Invalid aggregation"
            )

        working = working.dropna(subset=["value"])

        if working.empty:
            return {"data": []}

        grouped = (
            working.set_index("date")["value"]
            .resample(frequency_map[request.frequency])
        )

        if request.aggregation == "count":
            result = grouped.count()
        elif request.aggregation == "sum":
            result = grouped.sum()
        else:
            result = grouped.mean()

        result = result.dropna().head(1000)

        return {
            "data": [
                {
                    "date": index.strftime("%Y-%m-%d"),
                    "value": round(float(value), 4)
                }
                for index, value in result.items()
            ]
        }

    @router.post("/{dataset_id}/export/csv")
    def export_csv(dataset_id: str, request: AnalyticsRequest):
        df = apply_filters(
            load_dataset(dataset_id), request.filters
        )

        output = io.StringIO()
        df.to_csv(output, index=False)

        return StreamingResponse(
            iter([output.getvalue().encode("utf-8-sig")]),
            media_type="text/csv",
            headers={
                "Content-Disposition":
                f'attachment; filename="dataset_{dataset_id}_filtered.csv"'
            }
        )

    @router.post("/{dataset_id}/export/pdf")
    def export_pdf(dataset_id: str, request: AnalyticsRequest):
        df = apply_filters(
            load_dataset(dataset_id), request.filters
        )
        summary_data = get_summary(df)

        buffer = io.BytesIO()
        doc = SimpleDocTemplate(
            buffer, pagesize=A4,
            rightMargin=35, leftMargin=35
        )
        styles = getSampleStyleSheet()

        story = [
            Paragraph(
                "Advanced Analytics Report",
                styles["Title"]
            ),
            Spacer(1, 16),
            Paragraph(
                f"Dataset ID: {dataset_id}",
                styles["Normal"]
            ),
            Spacer(1, 12)
        ]

        table_data = [
            ["Metric", "Value"],
            ["Total Rows", str(summary_data["rows"])],
            ["Total Columns", str(summary_data["columns"])],
            ["Missing Cells", str(summary_data["missing_cells"])],
            ["Duplicate Rows", str(summary_data["duplicate_rows"])],
            ["Completeness", f'{summary_data["completeness"]}%'],
            ["Active Filters", str(len(request.filters))]
        ]

        table = Table(table_data, colWidths=[240, 220])
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0d9488")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
            ("PADDING", (0, 0), (-1, -1), 9)
        ]))

        story.append(table)
        story.append(Spacer(1, 18))
        story.append(
            Paragraph("Applied Filters", styles["Heading2"])
        )

        if request.filters:
            for rule in request.filters:
                story.append(Paragraph(
                    f"{rule.column}: {rule.operator} {rule.value}",
                    styles["Normal"]
                ))
        else:
            story.append(Paragraph(
                "No filters applied.", styles["Normal"]
            ))

        story.append(Spacer(1, 18))
        story.append(Paragraph(
            "Numeric Column Statistics",
            styles["Heading2"]
        ))

        numeric = df.select_dtypes(include="number")

        for col in numeric.columns[:20]:
            series = numeric[col].replace(
                [np.inf, -np.inf], np.nan
            ).dropna()

            if len(series):
                story.append(Paragraph(
                    f"{col}: mean={series.mean():.2f}, "
                    f"median={series.median():.2f}, "
                    f"min={series.min():.2f}, "
                    f"max={series.max():.2f}",
                    styles["Normal"]
                ))
                story.append(Spacer(1, 5))

        doc.build(story)
        buffer.seek(0)

        return StreamingResponse(
            buffer,
            media_type="application/pdf",
            headers={
                "Content-Disposition":
                f'attachment; filename="analytics_{dataset_id}.pdf"'
            }
        )

    return router
