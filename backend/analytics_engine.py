
import pandas as pd


def analyze_grouped_data(
    df,
    group_column,
    value_column,
    operation="sum"
):
    if group_column not in df.columns:
        raise ValueError("Invalid group column")

    if value_column not in df.columns:
        raise ValueError("Invalid value column")

    if not pd.api.types.is_numeric_dtype(
        df[value_column]
    ):
        raise ValueError(
            "Value column must be numeric"
        )

    allowed = {
        "sum": "sum",
        "mean": "mean",
        "min": "min",
        "max": "max",
        "count": "count"
    }

    if operation not in allowed:
        raise ValueError(
            "Unsupported operation"
        )

    result = (
        df.groupby(group_column, dropna=False)[
            value_column
        ]
        .agg(allowed[operation])
        .reset_index()
    )

    return result.to_dict(
        orient="records"
    )
