
import math
import numpy as np
import pandas as pd


# ==========================================
# 1. JSON SAFE CONVERSION
# ==========================================

def safe(value):
    """Convert Pandas and NumPy values into JSON-safe values."""

    if isinstance(value, dict):
        return {
            str(k): safe(v)
            for k, v in value.items()
        }

    if isinstance(value, (list, tuple)):
        return [safe(v) for v in value]

    if isinstance(value, np.ndarray):
        return [safe(v) for v in value.tolist()]

    if isinstance(value, (np.integer,)):
        return int(value)

    if isinstance(value, (np.bool_,)):
        return bool(value)

    if isinstance(value, (np.floating,)):
        value = float(value)

    if isinstance(value, float):
        if not math.isfinite(value):
            return None
        return value

    if isinstance(value, (pd.Timestamp,)):
        return value.isoformat()

    if value is pd.NaT or value is pd.NA:
        return None

    if value is None:
        return None

    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass

    return value


# ==========================================
# 2. ADVANCED DATA PROFILING
# ==========================================

def profile_advanced(df):
    """
    Generate complete dataset profiling:
    - rows and columns
    - missing values
    - duplicates
    - unique values
    - numeric statistics
    - categorical frequency
    - IQR outlier detection
    """

    column_profiles = []

    for col in df.columns:

        series = df[col]

        is_numeric = (
            pd.api.types.is_numeric_dtype(series)
            and not pd.api.types.is_bool_dtype(series)
        )

        profile = {
            "name": str(col),
            "dtype": str(series.dtype),
            "missing": int(series.isna().sum()),
            "missing_pct": round(
                float(series.isna().mean() * 100), 2
            ),
            "unique": int(series.nunique(dropna=True)),
            "examples": [
                safe(x)
                for x in series.dropna().head(3).tolist()
            ],
            "iqr_outliers": None,
            "statistics": None,
            "top_values": None
        }

        if is_numeric:

            values = pd.to_numeric(
                series, errors="coerce"
            ).replace(
                [np.inf, -np.inf], np.nan
            ).dropna()

            if not values.empty:

                q1 = values.quantile(0.25)
                q3 = values.quantile(0.75)
                iqr = q3 - q1

                profile["statistics"] = {
                    "mean": safe(values.mean()),
                    "median": safe(values.median()),
                    "std": safe(values.std()),
                    "min": safe(values.min()),
                    "max": safe(values.max()),
                    "q1": safe(q1),
                    "q3": safe(q3),
                    "iqr": safe(iqr)
                }

                if iqr > 0:
                    lower = q1 - 1.5 * iqr
                    upper = q3 + 1.5 * iqr

                    outliers = (
                        (values < lower)
                        | (values > upper)
                    )

                    profile["iqr_outliers"] = int(
                        outliers.sum()
                    )

                else:
                    profile["iqr_outliers"] = 0

        else:

            counts = (
                series.fillna("Missing")
                .astype(str)
                .value_counts()
                .head(10)
            )

            profile["top_values"] = [
                {
                    "value": str(value),
                    "count": int(count)
                }
                for value, count in counts.items()
            ]

        column_profiles.append(profile)

    return safe({
        "rows": int(len(df)),
        "columns": int(len(df.columns)),
        "missing_cells": int(
            df.isna().sum().sum()
        ),
        "duplicate_rows": int(
            df.duplicated().sum()
        ),
        "column_profiles": column_profiles
    })


# ==========================================
# 3. ADVANCED AUTOMATED DATA CLEANING
# ==========================================

def clean_advanced(
    df,
    numeric_strategy="median",
    categorical_strategy="mode",
    remove_duplicates=True,
    outlier_strategy="none"
):
    """
    Cleaning operations:
    - remove exact duplicates
    - fill numeric missing values
    - fill categorical missing values
    - cap or remove IQR outliers

    Returns:
        cleaned dataframe, cleaning log
    """

    numeric_allowed = [
        "mean", "median", "zero", "none"
    ]

    categorical_allowed = [
        "mode", "unknown", "none"
    ]

    outlier_allowed = [
        "none", "cap_iqr", "remove_iqr"
    ]

    if numeric_strategy not in numeric_allowed:
        raise ValueError(
            "Invalid numeric cleaning strategy"
        )

    if categorical_strategy not in categorical_allowed:
        raise ValueError(
            "Invalid categorical cleaning strategy"
        )

    if outlier_strategy not in outlier_allowed:
        raise ValueError(
            "Invalid outlier cleaning strategy"
        )

    cleaned = df.copy()
    cleaning_log = []

    # --------------------------------------
    # STEP 1: REMOVE DUPLICATES
    # --------------------------------------

    if remove_duplicates:

        before = len(cleaned)

        cleaned = cleaned.drop_duplicates().copy()

        removed = before - len(cleaned)

        cleaning_log.append(
            f"Removed {removed} duplicate rows"
        )

    # --------------------------------------
    # STEP 2: HANDLE MISSING VALUES
    # --------------------------------------

    for col in cleaned.columns:

        missing_count = int(
            cleaned[col].isna().sum()
        )

        if missing_count == 0:
            continue

        is_numeric = (
            pd.api.types.is_numeric_dtype(cleaned[col])
            and not pd.api.types.is_bool_dtype(
                cleaned[col]
            )
        )

        if is_numeric:

            if numeric_strategy == "none":
                continue

            values = cleaned[col].replace(
                [np.inf, -np.inf], np.nan
            )

            if numeric_strategy == "mean":
                fill_value = values.mean()

            elif numeric_strategy == "median":
                fill_value = values.median()

            else:
                fill_value = 0

            if pd.isna(fill_value):
                fill_value = 0

            cleaned[col] = cleaned[col].fillna(
                fill_value
            )

            cleaning_log.append(
                f"{col}: filled {missing_count} "
                f"numeric missing values using "
                f"{numeric_strategy}"
            )

        else:

            if categorical_strategy == "none":
                continue

            if categorical_strategy == "unknown":
                fill_value = "Unknown"

            else:
                mode = cleaned[col].mode(
                    dropna=True
                )

                fill_value = (
                    mode.iloc[0]
                    if not mode.empty
                    else "Unknown"
                )

            cleaned[col] = cleaned[col].fillna(
                fill_value
            )

            cleaning_log.append(
                f"{col}: filled {missing_count} "
                f"categorical missing values using "
                f"{categorical_strategy}"
            )

    # --------------------------------------
    # STEP 3: OUTLIER DETECTION
    # --------------------------------------

    if outlier_strategy != "none":

        remove_mask = pd.Series(
            False,
            index=cleaned.index
        )

        numeric_columns = cleaned.select_dtypes(
            include="number"
        ).columns

        for col in numeric_columns:

            values = cleaned[col].replace(
                [np.inf, -np.inf], np.nan
            ).dropna()

            if len(values) < 4:
                continue

            q1 = values.quantile(0.25)
            q3 = values.quantile(0.75)
            iqr = q3 - q1

            if iqr <= 0:
                continue

            lower = q1 - 1.5 * iqr
            upper = q3 + 1.5 * iqr

            outlier_mask = (
                (cleaned[col] < lower)
                | (cleaned[col] > upper)
            ).fillna(False)

            count = int(
                outlier_mask.sum()
            )

            if outlier_strategy == "cap_iqr":

                cleaned[col] = cleaned[col].clip(
                    lower=lower,
                    upper=upper
                )

                cleaning_log.append(
                    f"{col}: capped {count} "
                    f"outliers using IQR"
                )

            elif outlier_strategy == "remove_iqr":

                remove_mask = (
                    remove_mask | outlier_mask
                )

        if outlier_strategy == "remove_iqr":

            removed_count = int(
                remove_mask.sum()
            )

            cleaned = cleaned.loc[
                ~remove_mask
            ].copy()

            cleaning_log.append(
                f"Removed {removed_count} "
                f"rows containing IQR outliers"
            )

    cleaned = cleaned.reset_index(
        drop=True
    )

    return cleaned, cleaning_log


# ==========================================
# 4. AUTOMATED EDA CHART GENERATION
# ==========================================

def eda_chart(
    df,
    column,
    kind="frequency"
):
    """
    Generate chart-ready data.

    Supported chart types:
    - frequency
    - histogram
    - boxplot
    """

    if column not in df.columns:
        raise ValueError(
            f"Column '{column}' not found"
        )

    series = df[column]

    # --------------------------------------
    # FREQUENCY CHART
    # --------------------------------------

    if kind == "frequency":

        counts = (
            series.fillna("Missing")
            .astype(str)
            .value_counts()
            .head(15)
        )

        return [
            {
                "name": str(value),
                "value": int(count)
            }
            for value, count in counts.items()
        ]

    # Numeric validation
    if not pd.api.types.is_numeric_dtype(series):
        raise ValueError(
            "Histogram and boxplot require "
            "a numeric column"
        )

    values = pd.to_numeric(
        series,
        errors="coerce"
    ).replace(
        [np.inf, -np.inf], np.nan
    ).dropna()

    if values.empty:
        return []

    # --------------------------------------
    # HISTOGRAM
    # --------------------------------------

    if kind == "histogram":

        bins = min(
            12,
            max(
                1,
                int(np.sqrt(len(values)))
            )
        )

        counts, edges = np.histogram(
            values,
            bins=bins
        )

        return [
            {
                "name": (
                    f"{edges[i]:.2f} - "
                    f"{edges[i + 1]:.2f}"
                ),
                "value": int(counts[i])
            }
            for i in range(len(counts))
        ]

    # --------------------------------------
    # BOXPLOT STATISTICS
    # --------------------------------------

    if kind == "boxplot":

        q1 = values.quantile(0.25)
        q3 = values.quantile(0.75)

        return [
            safe({
                "min": values.min(),
                "q1": q1,
                "median": values.median(),
                "q3": q3,
                "max": values.max(),
                "iqr": q3 - q1
            })
        ]

    raise ValueError(
        f"Unsupported chart type: {kind}"
    )
