import io
import numpy as np
import pandas as pd

from xml.sax.saxutils import escape
from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle
)

from ai_insights import generate_insights


def make_report_router(load_dataset):

    router = APIRouter(
        prefix="/business-reports",
        tags=["Business Intelligence Reports"]
    )

    def build_report(dataset_id):

        df, metadata = load_dataset(dataset_id)

        rows, columns = df.shape
        missing = int(df.isna().sum().sum())
        duplicates = int(df.duplicated().sum())

        total = rows * columns

        completeness = round(
            (1 - missing / total) * 100, 2
        ) if total else 0

        quality = []
        statistics = []

        for column in df.columns:

            series = df[column]

            quality.append({
                "column": str(column),
                "type": str(series.dtype),
                "missing": int(series.isna().sum()),
                "unique": int(series.nunique())
            })

            if pd.api.types.is_numeric_dtype(series):

                values = series.replace(
                    [np.inf, -np.inf], np.nan
                ).dropna()

                if not values.empty:
                    statistics.append({
                        "column": str(column),
                        "mean": round(float(values.mean()), 2),
                        "median": round(float(values.median()), 2),
                        "minimum": round(float(values.min()), 2),
                        "maximum": round(float(values.max()), 2)
                    })

        analysis = generate_insights(df)

        return {
            "filename": metadata["filename"],
            "rows": rows,
            "columns": columns,
            "missing_cells": missing,
            "duplicate_rows": duplicates,
            "completeness": completeness,
            "quality": quality,
            "statistics": statistics,
            "insights": analysis["insights"],
            "recommendations": analysis["recommendations"]
        }

    # Report preview
    @router.get("/{dataset_id}/summary")
    def summary(dataset_id: str):
        return build_report(dataset_id)

    # PDF report
    @router.get("/{dataset_id}/pdf")
    def download_pdf(dataset_id: str):

        report = build_report(dataset_id)

        buffer = io.BytesIO()
        styles = getSampleStyleSheet()

        document = SimpleDocTemplate(
            buffer,
            pagesize=A4
        )

        elements = []

        def heading(text):
            elements.append(
                Paragraph(text, styles["Heading2"])
            )
            elements.append(Spacer(1, 10))

        def add_table(data):

            table = Table(data, repeatRows=1)

            table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0),
                 colors.HexColor("#0f766e")),

                ("TEXTCOLOR", (0, 0), (-1, 0),
                 colors.white),

                ("FONTNAME", (0, 0), (-1, 0),
                 "Helvetica-Bold"),

                ("BOTTOMPADDING", (0, 0), (-1, 0), 10),

                ("GRID", (0, 0), (-1, -1),
                 0.5, colors.lightgrey),

                ("ROWBACKGROUNDS", (0, 1), (-1, -1),
                 [colors.white, colors.whitesmoke])
            ]))

            elements.append(table)
            elements.append(Spacer(1, 15))

        elements.append(Paragraph(
            "Business Intelligence Report",
            styles["Title"]
        ))

        elements.append(Paragraph(
            escape(report["filename"]),
            styles["Normal"]
        ))

        elements.append(Spacer(1, 20))

        heading("1. Executive Summary")

        add_table([
            ["Metric", "Value"],
            ["Total Rows", report["rows"]],
            ["Total Columns", report["columns"]],
            ["Missing Cells", report["missing_cells"]],
            ["Duplicate Rows", report["duplicate_rows"]],
            ["Completeness", f'{report["completeness"]}%']
        ])

        heading("2. Data Quality")

        quality_rows = [
            ["Column", "Type", "Missing", "Unique"]
        ]

        for item in report["quality"]:
            quality_rows.append([
                Paragraph(
                    escape(item["column"]),
                    styles["Normal"]
                ),
                item["type"],
                item["missing"],
                item["unique"]
            ])

        add_table(quality_rows)

        heading("3. Statistical Analysis")

        stats_rows = [
            ["Column", "Mean", "Median", "Min", "Max"]
        ]

        for item in report["statistics"]:
            stats_rows.append([
                Paragraph(
                    escape(item["column"]),
                    styles["Normal"]
                ),
                item["mean"],
                item["median"],
                item["minimum"],
                item["maximum"]
            ])

        add_table(stats_rows)

        heading("4. Automated Insights")

        for item in report["insights"]:

            elements.append(Paragraph(
                "<b>" + escape(item["title"]) + "</b>",
                styles["Normal"]
            ))

            elements.append(Paragraph(
                escape(item["message"]),
                styles["Normal"]
            ))

            elements.append(Spacer(1, 8))

        heading("5. Recommendations")

        for item in report["recommendations"]:
            elements.append(Paragraph(
                escape(item),
                styles["Normal"]
            ))
            elements.append(Spacer(1, 8))

        document.build(elements)
        buffer.seek(0)

        return StreamingResponse(
            buffer,
            media_type="application/pdf",
            headers={
                "Content-Disposition":
                    "attachment; filename=business_report.pdf"
            }
        )

    # Excel report
    @router.get("/{dataset_id}/excel")
    def download_excel(dataset_id: str):

        report = build_report(dataset_id)

        buffer = io.BytesIO()

        summary = pd.DataFrame([{
            "Dataset": report["filename"],
            "Rows": report["rows"],
            "Columns": report["columns"],
            "Missing Cells": report["missing_cells"],
            "Duplicate Rows": report["duplicate_rows"],
            "Completeness (%)": report["completeness"]
        }])

        with pd.ExcelWriter(
            buffer,
            engine="openpyxl"
        ) as writer:

            summary.to_excel(
                writer,
                sheet_name="Executive Summary",
                index=False
            )

            pd.DataFrame(report["quality"]).to_excel(
                writer,
                sheet_name="Data Quality",
                index=False
            )

            pd.DataFrame(report["statistics"]).to_excel(
                writer,
                sheet_name="Statistics",
                index=False
            )

            pd.DataFrame(report["insights"]).to_excel(
                writer,
                sheet_name="Insights",
                index=False
            )

            pd.DataFrame({
                "Recommendations": report["recommendations"]
            }).to_excel(
                writer,
                sheet_name="Recommendations",
                index=False
            )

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
                    "attachment; filename=business_report.xlsx"
            }
        )

    return router