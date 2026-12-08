
import pandas as pd

from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestRegressor
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    mean_absolute_error,
    r2_score,
    accuracy_score
)
from sklearn.ensemble import IsolationForest


def train_model(df, target):
    if target not in df.columns:
        raise ValueError("Target column not found")

    df = df.dropna(subset=[target]).copy()

    X = df.drop(columns=[target])
    y = df[target]

    X = pd.get_dummies(X, dummy_na=True)
    X = X.fillna(X.median()).fillna(0)

    if len(df) < 20:
        raise ValueError(
            "At least 20 rows required"
        )

    is_classification = (
        not pd.api.types.is_numeric_dtype(y)
        or y.nunique() <= 10
    )

    if is_classification:
        model = RandomForestClassifier(
            n_estimators=100,
            random_state=42
        )
    else:
        model = RandomForestRegressor(
            n_estimators=100,
            random_state=42
        )

    X_train, X_test, y_train, y_test = (
        train_test_split(
            X, y,
            test_size=0.2,
            random_state=42
        )
    )

    model.fit(X_train, y_train)
    predictions = model.predict(X_test)

    if is_classification:
        return {
            "task": "classification",
            "accuracy": float(
                accuracy_score(y_test, predictions)
            )
        }

    return {
        "task": "regression",
        "mae": float(
            mean_absolute_error(
                y_test, predictions
            )
        ),
        "r2": float(
            r2_score(y_test, predictions)
        )
    }


def detect_anomalies(df):
    numeric = df.select_dtypes(
        include="number"
    ).copy()

    if numeric.empty or len(numeric) < 10:
        raise ValueError(
            "Need numeric data with at least 10 rows"
        )

    numeric = numeric.fillna(
        numeric.median()
    ).fillna(0)

    model = IsolationForest(
        contamination=0.05,
        random_state=42
    )

    labels = model.fit_predict(numeric)

    result = df.copy()
    result["is_anomaly"] = labels == -1

    return result
