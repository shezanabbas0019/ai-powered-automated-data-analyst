from pathlib import Path
import json
import os
from typing import Callable

import numpy as np
import pandas as pd
import requests

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from sklearn.ensemble import (
    IsolationForest,
    RandomForestClassifier,
    RandomForestRegressor,
)
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    mean_absolute_error,
    r2_score,
)
from sklearn.model_selection import train_test_split
from polars_engine import profile_large_dataset
# ==========================================
# GEMINI AI CONFIGURATION
# ==========================================

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL = "gemini-3.5-flash-lite"

GEMINI_URL = (
    "https://generativelanguage.googleapis.com/v1beta/"
    f"models/{GEMINI_MODEL}:generateContent"
)


# ==========================================
# REQUEST MODELS
# ==========================================

class Question(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    use_ollama: bool = True


class AnomalyOptions(BaseModel):
    columns: list[str] = Field(default_factory=list)
    contamination: float = Field(
        default=0.05, ge=0.001, le=0.3
    )


class PredictionOptions(BaseModel):
    target: str
    features: list[str] = Field(default_factory=list)
    task: str = "auto"


# ==========================================
# JSON CONVERSION
# ==========================================

def native(value):
    if isinstance(value, dict):
        return {
            str(k): native(v)
            for k, v in value.items()
        }

    if isinstance(value, (list, tuple)):
        return [native(v) for v in value]

    if isinstance(value, np.integer):
        return int(value)

    if isinstance(value, (np.floating, float)):
        return (
            float(value)
            if np.isfinite(value)
            else None
        )

    if isinstance(value, pd.Timestamp):
        return value.isoformat()

    if pd.isna(value):
        return None

    return value


# ==========================================
# PHASE 6 ROUTER
# ==========================================

def make_phase6_router(
    load_dataset: Callable,
    get_large_dataset: Callable | None = None
):

    router = APIRouter(
        prefix="/phase6",
        tags=["Phase 6: AI and ML"],
    )
    def large_dataset_profile(dataset_id):

        if get_large_dataset is None:
            raise HTTPException(
                status_code=500,
                detail="Large dataset access is not configured"
            )

        metadata = get_large_dataset(dataset_id)

        profile = profile_large_dataset(
            metadata["path"]
        )

        return metadata, profile


    def dataset(dataset_id):
        result = load_dataset(dataset_id)

        # Existing loader returns a DataFrame
        if isinstance(result, pd.DataFrame):
            df = result

        # Existing loader returns a tuple, e.g. (df, metadata)
        elif isinstance(result, tuple):
            df = next(
                (item for item in result
                 if isinstance(item, pd.DataFrame)),
                None
            )

        # Existing loader returns a dictionary
        elif isinstance(result, dict):
            df = None

            for key in ("df", "dataframe", "data"):
                value = result.get(key)

                if isinstance(value, pd.DataFrame):
                    df = value
                    break

            if df is None:
                raise HTTPException(
                    status_code=500,
                    detail=(
                        "Dataset loader returned a dictionary "
                        "without a pandas DataFrame"
                    ),
                )

        # Existing loader returns a CSV, Excel, or pickle path
        elif isinstance(result, (str, Path)):
            path = Path(result)

            if not path.is_file():
                raise HTTPException(
                    status_code=404,
                    detail="Dataset file not found",
                )

            extension = path.suffix.lower()

            if extension == ".csv":
                df = pd.read_csv(path)
            elif extension in (".xlsx", ".xls"):
                df = pd.read_excel(path)
            elif extension in (".pkl", ".pickle"):
                # Only load trusted application-created pickle files.
                df = pd.read_pickle(path)
            else:
                raise HTTPException(
                    status_code=400,
                    detail="Unsupported dataset file format",
                )

        else:
            raise HTTPException(
                status_code=500,
                detail=(
                    "Unsupported dataset loader result: "
                    f"{type(result).__name__}"
                ),
            )

        if not isinstance(df, pd.DataFrame):
            raise HTTPException(
                status_code=500,
                detail="Could not obtain a pandas DataFrame",
            )

        if df.empty:
            raise HTTPException(
                status_code=400,
                detail="Dataset is empty",
            )

        return df.copy()

    # ======================================
    # 1. DATASET OVERVIEW
    # ======================================

    @router.get("/{dataset_id}/overview")
    def overview(dataset_id: str):
        df = dataset(dataset_id)

        numeric = df.select_dtypes(
            include="number"
        ).columns.tolist()

        categorical = [
            str(c)
            for c in df.columns
            if c not in numeric
        ]

        return {
            "rows": len(df),
            "columns": [
                str(c) for c in df.columns
            ],
            "numeric_columns": numeric,
            "categorical_columns": categorical,
            "missing_cells": int(
                df.isna().sum().sum()
            ),
            "duplicate_rows": int(
                df.duplicated().sum()
            ),
        }

    # ======================================
    # 2. AUTOMATIC CHART RECOMMENDATIONS
    # ======================================

    @router.get("/{dataset_id}/recommendations")
    def recommendations(dataset_id: str):

        # Try the scalable large-dataset engine first.
        if get_large_dataset is not None:
            try:
                metadata, profile = large_dataset_profile(
                    dataset_id
                )

                numeric = profile.get(
                    "numeric_columns", []
                )

                categorical = profile.get(
                    "categorical_columns", []
                )

                charts = []

                for column in numeric[:5]:
                    charts.append({
                        "type": "histogram",
                        "column": str(column),
                        "reason": "Explore numeric distribution",
                    })

                for column in categorical[:5]:
                    charts.append({
                        "type": "bar",
                        "column": str(column),
                        "reason": "Compare category frequencies",
                    })

                if len(numeric) >= 2:
                    charts.append({
                        "type": "scatter",
                        "x": str(numeric[0]),
                        "y": str(numeric[1]),
                        "reason": "Explore relationships",
                    })

                kpis = [
                    {
                        "label": "Rows",
                        "value": profile["rows"],
                    },
                    {
                        "label": "Columns",
                        "value": profile["columns"],
                    },
                    {
                        "label": "Missing cells",
                        "value": profile["missing_values"],
                    },
                ]

                return {
                    "kpis": kpis,
                    "charts": charts,
                }

            except HTTPException as exc:
                if exc.status_code != 404:
                    raise

        # Fallback for ordinary Pandas datasets.
        df = dataset(dataset_id)

        numeric = df.select_dtypes(
            include="number"
        ).columns.tolist()

        categorical = [
            c for c in df.columns
            if c not in numeric
        ]

        charts = []

        for column in numeric[:5]:
            charts.append({
                "type": "histogram",
                "column": str(column),
                "reason": "Explore numeric distribution",
            })

        for column in categorical[:5]:
            charts.append({
                "type": "bar",
                "column": str(column),
                "reason": "Compare category frequencies",
            })

        if len(numeric) >= 2:
            charts.append({
                "type": "scatter",
                "x": str(numeric[0]),
                "y": str(numeric[1]),
                "reason": "Explore relationships",
            })

        return {
            "kpis": [
                {"label": "Rows", "value": len(df)},
                {"label": "Columns", "value": len(df.columns)},
                {
                    "label": "Missing cells",
                    "value": int(df.isna().sum().sum()),
                },
                {
                    "label": "Duplicate rows",
                    "value": int(df.duplicated().sum()),
                },
            ],
            "charts": charts,
        }

    @router.post("/{dataset_id}/ask")
    def ask(
        dataset_id: str,
        payload: Question,
    ):
        df = dataset(dataset_id)
        q = payload.question.lower()

        numeric = df.select_dtypes(
            include="number"
        )

        facts = {
            "rows": len(df),
            "columns": len(df.columns),
            "column_names": [
                str(c) for c in df.columns
            ],
            "missing_cells": int(
                df.isna().sum().sum()
            ),
            "duplicate_rows": int(
                df.duplicated().sum()
            ),
        }

        if len(numeric.columns):
            facts["numeric_summary"] = native(
                numeric.describe()
                .round(3)
                .to_dict()
            )

        # Reliable computed answers without AI.
        if "missing" in q or "null" in q:
            answer = (
                "Missing values by column: "
                + json.dumps(
                    native(
                        df.isna().sum().to_dict()
                    )
                )
            )

        elif "duplicate" in q:
            answer = (
                f"The dataset contains "
                f"{facts['duplicate_rows']} "
                f"duplicate rows."
            )

        elif "row" in q or "record" in q:
            answer = (
                f"The dataset contains "
                f"{len(df)} rows and "
                f"{len(df.columns)} columns."
            )

        elif "column" in q or "feature" in q:
            answer = (
                "Columns: "
                + ", ".join(
                    facts["column_names"]
                )
            )

        else:
            answer = (
                f"This dataset has "
                f"{len(df)} rows, "
                f"{len(df.columns)} columns "
                f"and {facts['missing_cells']} "
                f"missing cells."
            )

        source = "computed"


        # Optional Gemini AI explanation.
        if payload.use_ollama and GEMINI_API_KEY:
            prompt = (
                "You are a data analyst. "
                "Answer ONLY from the computed "
                "dataset facts below. "
                "Do not invent figures. "
                "If facts are insufficient, "
                "say so. "
                "Never suggest executing code "
                "or SQL.\nFacts: "
                + json.dumps(
                    facts, default=str
                )[:14000]
                + "\nQuestion: "
                + payload.question
                + "\nAnswer:"
            )

            try:
                response = requests.post(
                    GEMINI_URL,
                    headers={
                        "Content-Type": "application/json",
                        "x-goog-api-key": GEMINI_API_KEY,
                    },
                    json={
                        "contents": [
                            {
                                "parts": [
                                    {"text": prompt}
                                ]
                            }
                        ],
                        "generationConfig": {
                            "temperature": 0
                        },
                    },
                    timeout=60,
                )

                response.raise_for_status()

                data = response.json()
                candidates = data.get("candidates", [])

                if candidates:
                    parts = (
                        candidates[0]
                        .get("content", {})
                        .get("parts", [])
                    )

                    gemini_answer = "\n".join(
                        part.get("text", "")
                        for part in parts
                        if part.get("text")
                    ).strip()

                    if gemini_answer:
                        answer = gemini_answer
                        source = "gemini_summary"

            except (
                requests.RequestException,
                ValueError,
                KeyError,
                IndexError,
                TypeError,
            ):
                # Keep the computed answer if Gemini
                # is unavailable or returns an invalid response.
                pass


        return {
            "answer": answer,
            "source": source,
            "facts": facts,
        }

    # ======================================
    # 4. ANOMALY DETECTION
    # ======================================

    @router.post("/{dataset_id}/anomalies")
    def anomalies(
        dataset_id: str,
        options: AnomalyOptions,
    ):
        df = dataset(dataset_id)

        numeric = df.select_dtypes(
            include="number"
        )

        cols = (
            options.columns
            or numeric.columns.tolist()
        )

        if (
            not cols
            or any(
                c not in numeric.columns
                for c in cols
            )
        ):
            raise HTTPException(
                status_code=400,
                detail=(
                    "Choose valid numeric columns"
                ),
            )

        if len(df) < 10:
            raise HTTPException(
                status_code=400,
                detail=(
                    "At least 10 rows are required"
                ),
            )

        X = numeric[cols].replace(
            [np.inf, -np.inf],
            np.nan,
        )

        X = (
            X.fillna(X.median())
            .fillna(0)
        )

        model = IsolationForest(
            contamination=options.contamination,
            random_state=42,
            n_estimators=100,
        )

        labels = model.fit_predict(X)
        scores = model.decision_function(X)

        indices = np.flatnonzero(
            labels == -1
        )

        examples = [
            {
                "row_index": int(i),
                "anomaly_score": round(
                    float(scores[i]), 5
                ),
                "values": native(
                    df.iloc[int(i)][cols]
                    .to_dict()
                ),
            }
            for i in indices[:100]
        ]

        return {
            "total_rows": len(df),
            "anomaly_count": len(indices),
            "anomaly_rate": round(
                len(indices) / len(df), 4
            ),
            "columns": cols,
            "examples": examples,
            "note": (
                "Unsupervised statistical "
                "anomalies are not proof "
                "of fraud or error."
            ),
        }

    # ======================================
    # 5. PREDICTIVE ANALYTICS
    # ======================================

    @router.post("/{dataset_id}/predict")
    def predict(
        dataset_id: str,
        options: PredictionOptions,
    ):
        df = dataset(dataset_id)

        if options.target not in df.columns:
            raise HTTPException(
                status_code=400,
                detail="Target column not found",
            )

        features = (
            options.features
            or [
                c for c in df.columns
                if c != options.target
            ]
        )

        if (
            not features
            or options.target in features
            or any(
                c not in df.columns
                for c in features
            )
        ):
            raise HTTPException(
                status_code=400,
                detail=(
                    "Choose valid feature columns "
                    "different from target"
                ),
            )

        if len(df) > 100000:
            raise HTTPException(
                status_code=400,
                detail=(
                    "For this demo, use a dataset "
                    "of at most 100,000 rows"
                ),
            )

        working = (
            df[features + [options.target]]
            .dropna(subset=[options.target])
            .copy()
        )

        if len(working) < 30:
            raise HTTPException(
                status_code=400,
                detail=(
                    "At least 30 labeled rows "
                    "are required"
                ),
            )

        y = working[options.target]
        task = options.task

        if task == "auto":
            task = (
                "regression"
                if (
                    pd.api.types.is_numeric_dtype(y)
                    and y.nunique() > 15
                )
                else "classification"
            )

        if task not in (
            "classification",
            "regression",
        ):
            raise HTTPException(
                status_code=400,
                detail=(
                    "Task must be auto, "
                    "classification or regression"
                ),
            )

        if task == "regression":
            y = pd.to_numeric(
                y, errors="coerce"
            )

            valid = y.notna()
            working = working.loc[valid]
            y = y.loc[valid]

        elif (
            y.nunique() < 2
            or y.nunique() > 30
        ):
            raise HTTPException(
                status_code=400,
                detail=(
                    "Classification requires "
                    "2–30 distinct target classes"
                ),
            )

        if len(working) < 30:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Insufficient valid "
                    "training rows"
                ),
            )

        X = working[features].copy()

        for c in X.columns:
            if pd.api.types.is_datetime64_any_dtype(
                X[c]
            ):
                X[c] = X[c].astype(str)

            if pd.api.types.is_numeric_dtype(
                X[c]
            ):
                X[c] = (
                    X[c]
                    .replace(
                        [np.inf, -np.inf],
                        np.nan,
                    )
                    .fillna(X[c].median())
                    .fillna(0)
                )
            else:
                X[c] = (
                    X[c]
                    .fillna("Missing")
                    .astype(str)
                )

        X = pd.get_dummies(
            X,
            dummy_na=False,
            dtype=int,
        )

        if X.shape[1] > 500:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Too many encoded features "
                    "(over 500); choose "
                    "fewer columns"
                ),
            )

        stratify = (
            y
            if (
                task == "classification"
                and y.value_counts().min() >= 2
            )
            else None
        )

        try:
            (
                X_train,
                X_test,
                y_train,
                y_test,
            ) = train_test_split(
                X,
                y,
                test_size=0.2,
                random_state=42,
                stratify=stratify,
            )

            if task == "regression":
                model = RandomForestRegressor(
                    n_estimators=80,
                    random_state=42,
                    n_jobs=-1,
                )
            else:
                model = RandomForestClassifier(
                    n_estimators=80,
                    random_state=42,
                    n_jobs=-1,
                )

            model.fit(X_train, y_train)
            predictions = model.predict(X_test)

        except ValueError as exc:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Model training failed: {exc}"
                ),
            ) from exc

        if task == "regression":
            metrics = {
                "mae": round(
                    float(
                        mean_absolute_error(
                            y_test, predictions
                        )
                    ),
                    4,
                ),
                "r2": round(
                    float(
                        r2_score(
                            y_test, predictions
                        )
                    ),
                    4,
                ),
            }
        else:
            metrics = {
                "accuracy": round(
                    float(
                        accuracy_score(
                            y_test, predictions
                        )
                    ),
                    4,
                ),
                "weighted_f1": round(
                    float(
                        f1_score(
                            y_test,
                            predictions,
                            average="weighted",
                            zero_division=0,
                        )
                    ),
                    4,
                ),
            }

        importance = sorted(
            zip(
                X.columns,
                model.feature_importances_,
            ),
            key=lambda item: -item[1],
        )[:12]

        return {
            "task": task,
            "target": options.target,
            "train_rows": len(X_train),
            "test_rows": len(X_test),
            "metrics": metrics,
            "feature_importance": [
                {
                    "feature": str(k),
                    "importance": round(
                        float(v), 4
                    ),
                }
                for k, v in importance
            ],
            "note": (
                "Exploratory baseline only. "
                "Random split can overestimate "
                "performance on time-series, "
                "grouped or leakage-prone data."
            ),
        }

    return router
