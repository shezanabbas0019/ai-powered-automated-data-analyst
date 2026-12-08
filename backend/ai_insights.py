
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest


def safe_value(value):
    if isinstance(value, np.generic):
        value = value.item()

    if isinstance(value, (pd.Timestamp, pd.Timedelta)):
        return str(value)

    if isinstance(value, float) and not np.isfinite(value):
        return None

    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass

    return value


def generate_insights(df):
    rows, columns = df.shape
    missing = df.isna().sum()
    missing_cells = int(missing.sum())
    duplicate_rows = int(df.duplicated().sum())

    total_cells = rows * columns
    completeness = round(
        100 * (total_cells - missing_cells) / total_cells, 2
    ) if total_cells else 0

    insights = [{
        "type": "overview",
        "title": "Dataset Overview",
        "message": (
            f"The dataset contains {rows:,} rows and "
            f"{columns:,} columns. Completeness is "
            f"{completeness}%."
        )
    }]

    recommendations = []

    if duplicate_rows:
        insights.append({
            "type": "warning",
            "title": "Duplicate Records",
            "message": f"Found {duplicate_rows:,} duplicate rows."
        })
        recommendations.append(
            "Review duplicate records before removing them."
        )

    for column in df.columns:
        count = int(missing[column])

        if count == 0:
            continue

        percentage = round(count / rows * 100, 2) if rows else 0

        insights.append({
            "type": "warning",
            "title": f"Missing Values: {column}",
            "message": (
                f"{column} has {count:,} missing values "
                f"({percentage}% of rows)."
            )
        })

        if pd.api.types.is_numeric_dtype(df[column]):
            recommendations.append(
                f"Consider median imputation for {column}."
            )
        else:
            recommendations.append(
                f"Review missing categories in {column}."
            )

    numeric = df.select_dtypes(include="number")

    for column in numeric.columns:
        series = pd.to_numeric(
            numeric[column], errors="coerce"
        ).replace([np.inf, -np.inf], np.nan).dropna()

        if series.empty:
            continue

        insights.append({
            "type": "numeric",
            "title": f"Numeric Summary: {column}",
            "message": (
                f"Mean: {series.mean():.2f}, "
                f"median: {series.median():.2f}, "
                f"minimum: {series.min():.2f}, "
                f"maximum: {series.max():.2f}."
            )
        })

    return {
        "rows": rows,
        "columns": columns,
        "missing_cells": missing_cells,
        "duplicate_rows": duplicate_rows,
        "completeness": completeness,
        "insights": insights[:100],
        "recommendations": recommendations[:50]
    }


def detect_anomalies(df, contamination=0.05):
    if not 0 < contamination <= 0.25:
        raise ValueError("Contamination must be between 0 and 0.25")

    numeric = df.select_dtypes(include="number").copy()
    numeric = numeric.replace([np.inf, -np.inf], np.nan)

    usable = [
        column for column in numeric.columns
        if numeric[column].notna().any()
        and numeric[column].nunique(dropna=True) > 1
    ]

    if len(df) < 10 or not usable:
        return {
            "anomaly_count": 0,
            "anomaly_percentage": 0,
            "sample": [],
            "features_used": [],
            "message": (
                "At least 10 rows and one varying numeric "
                "column are required."
            )
        }

    features = numeric[usable]
    features = features.fillna(features.median())

    model = IsolationForest(
        n_estimators=100,
        contamination=contamination,
        random_state=42
    )

    predictions = model.fit_predict(features)
    positions = np.flatnonzero(predictions == -1)

    sample = []

    for position in positions[:20]:
        record = {
            str(key): safe_value(value)
            for key, value in df.iloc[position].items()
        }

        sample.append({
            "row_position": int(position),
            "values": record
        })

    count = len(positions)

    return {
        "anomaly_count": count,
        "anomaly_percentage": round(
            count / len(df) * 100, 2
        ),
        "sample": sample,
        "features_used": usable,
        "message": (
            "Potential anomalies detected using Isolation "
            "Forest. Review before removing any records."
        )
    }


def recommend_charts(df):
    recommendations = []

    numeric = df.select_dtypes(
        include="number"
    ).columns.tolist()

    categorical = df.select_dtypes(
        include=["object", "category", "string"]
    ).columns.tolist()

    for column in numeric[:10]:
        recommendations.append({
            "chart": "histogram",
            "columns": [column],
            "reason": f"Explore the distribution of {column}."
        })

    for column in categorical[:10]:
        if df[column].nunique(dropna=True) <= 20:
            recommendations.append({
                "chart": "bar",
                "columns": [column],
                "reason": (
                    f"Compare category frequencies in {column}."
                )
            })

    if len(numeric) >= 2:
        recommendations.append({
            "chart": "scatter",
            "columns": numeric[:2],
            "reason": (
                "Explore relationships between numeric variables."
            )
        })

        recommendations.append({
            "chart": "correlation_heatmap",
            "columns": numeric[:10],
            "reason": (
                "Compare linear relationships between "
                "numeric columns."
            )
        })

    return recommendations
