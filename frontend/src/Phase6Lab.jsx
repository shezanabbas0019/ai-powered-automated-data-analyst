
import React, { useEffect, useState } from "react";

import {
  ResponsiveContainer,
  BarChart,
  Bar,
  CartesianGrid,
  XAxis,
  YAxis,
  Tooltip
} from "recharts";

const API = (
  import.meta.env.VITE_API_URL ||
  "http://127.0.0.1:8000"
).replace(/\/$/, "");

// ==========================================
// API HELPERS
// ==========================================

async function request(path, options = {}) {
  const response = await fetch(API + path, options);

  const result = await response
    .json()
    .catch(() => ({}));

  if (!response.ok) {
    throw new Error(
      typeof result.detail === "string"
        ? result.detail
        : `HTTP ${response.status}`
    );
  }

  return result;
}

function post(path, body) {
  return request(path, {
    method: "POST",
    headers: {
      "Content-Type": "application/json"
    },
    body: JSON.stringify(body)
  });
}

// ==========================================
// PHASE 6 COMPONENT
// ==========================================

export default function Phase6Lab({ datasetId }) {
  const [overview, setOverview] = useState(null);
  const [recommendations, setRecommendations] =
    useState(null);

  const [question, setQuestion] = useState(
    "How many rows and columns are there?"
  );

  const [answer, setAnswer] = useState(null);
  const [useOllama, setUseOllama] = useState(true);

  const [anomalyColumns, setAnomalyColumns] =
    useState([]);

  const [contamination, setContamination] =
    useState(0.05);

  const [anomalies, setAnomalies] = useState(null);

  const [target, setTarget] = useState("");
  const [features, setFeatures] = useState([]);
  const [task, setTask] = useState("auto");
  const [prediction, setPrediction] = useState(null);

  const [loading, setLoading] = useState("");
  const [error, setError] = useState("");

  const base =
    `/phase6/${encodeURIComponent(datasetId)}`;

  // ========================================
  // LOAD OVERVIEW AND RECOMMENDATIONS
  // ========================================

  useEffect(() => {
    let active = true;

    setOverview(null);
    setRecommendations(null);
    setError("");
    setAnomalies(null);
    setPrediction(null);
    setAnswer(null);
    setAnomalyColumns([]);
    setFeatures([]);

    Promise.all([
      request(base + "/overview"),
      request(base + "/recommendations")
    ])
      .then(([overviewResult, recommendationResult]) => {
        if (!active) return;

        setOverview(overviewResult);
        setRecommendations(recommendationResult);

        setTarget(
          overviewResult.columns.at(-1) || ""
        );
      })
      .catch((err) => {
        if (active) {
          setError(err.message);
        }
      });

    return () => {
      active = false;
    };
  }, [datasetId]);

  // ========================================
  // RUN ACTION
  // ========================================

  async function run(name, action, setter) {
    setLoading(name);
    setError("");

    try {
      const result = await action();
      setter(result);
    } catch (err) {
      setError(`${name}: ${err.message}`);
    } finally {
      setLoading("");
    }
  }

  function toggle(value, values, setter) {
    setter(
      values.includes(value)
        ? values.filter((item) => item !== value)
        : [...values, value]
    );
  }

  const numeric = overview?.numeric_columns || [];
  const columns = overview?.columns || [];

  function format(value) {
    return typeof value === "number"
      ? value.toLocaleString(undefined, {
          maximumFractionDigits: 4
        })
      : String(value ?? "—");
  }

  // ========================================
  // UI
  // ========================================

  return (
    <section className="panel ai-ml-lab" id="phase6">
      <div className="section-heading">
        <h2> Intelligent AI & ML Lab</h2>

        <span>
          Dataset: {datasetId.slice(0, 8)}...
        </span>
      </div>

      {error && (
        <div className="alert error" role="alert">
          {error}
        </div>
      )}

      {!overview ? (
        <p>
          {error
            ? "Unable to load Phase 6 analytics."
            : "Loading Phase 6 analytics..."}
        </p>
      ) : (
        <>
          {/* KPI CARDS */}

          <div className="phase6-kpis">
            {(recommendations?.kpis || []).map((kpi) => (
              <article key={kpi.label}>
                <small>{kpi.label}</small>
                <strong>{format(kpi.value)}</strong>
              </article>
            ))}
          </div>

          {/* ================================= */}
          {/* 1. NATURAL LANGUAGE ANALYTICS */}
          {/* ================================= */}

          <div className="phase6-card">
            <h3>1. Ask Questions About Your Data</h3>

            <form
              onSubmit={(event) => {
                event.preventDefault();

                run(
                  "AI question",
                  () =>
                    post(base + "/ask", {
                      question,
                      use_ollama: useOllama
                    }),
                  setAnswer
                );
              }}
            >
              <textarea
                rows={3}
                value={question}
                onChange={(event) =>
                  setQuestion(event.target.value)
                }
                placeholder="Ask about your dataset"
              />

              <label>
                <input
                  type="checkbox"
                  checked={useOllama}
                  onChange={(event) =>
                    setUseOllama(event.target.checked)
                  }
                />

                Use local Ollama when available
              </label>

              <button
                className="primary-btn"
                disabled={
                  !!loading ||
                  question.trim().length < 3
                }
              >
                Ask AI
              </button>
            </form>

            {answer && (
              <div className="phase6-result">
                <small>
                  Source: {answer.source}
                </small>

                <p style={{ whiteSpace: "pre-wrap" }}>
                  {answer.answer}
                </p>
              </div>
            )}
          </div>

          {/* ================================= */}
          {/* 2. DASHBOARD RECOMMENDATIONS */}
          {/* ================================= */}

          <div className="phase6-card">
            <h3>
              2. Automatic Dashboard Recommendations
            </h3>

            <div className="phase6-grid">
              {(recommendations?.charts || []).map(
                (chart, index) => (
                  <article key={index}>
                    <strong>
                      {chart.type.toUpperCase()}
                    </strong>

                    <p>
                      {chart.column ||
                        `${chart.x} vs ${chart.y}`}
                    </p>

                    <small>{chart.reason}</small>
                  </article>
                )
              )}
            </div>

            <p className="phase6-muted">
              Recommendations describe useful charts.
              Use your existing Phase 4 dashboard
              to build them.
            </p>
          </div>

          {/* ================================= */}
          {/* 3. ANOMALY DETECTION */}
          {/* ================================= */}

          <div className="phase6-card">
            <h3>3. Detect Anomalies</h3>

            <p className="phase6-muted">
              Choose numeric columns, or leave all
              unchecked to use every numeric column.
            </p>

            <div className="phase6-options">
              {numeric.map((name) => (
                <label key={name}>
                  <input
                    type="checkbox"
                    checked={anomalyColumns.includes(name)}
                    onChange={() =>
                      toggle(
                        name,
                        anomalyColumns,
                        setAnomalyColumns
                      )
                    }
                  />

                  {name}
                </label>
              ))}
            </div>

            <label>
              Expected anomaly fraction:
              {" "}
              {Math.round(contamination * 100)}%

              <input
                type="range"
                min="0.01"
                max="0.2"
                step="0.01"
                value={contamination}
                onChange={(event) =>
                  setContamination(
                    Number(event.target.value)
                  )
                }
              />
            </label>

            <button
              type="button"
              className="primary-btn"
              disabled={!!loading || !numeric.length}
              onClick={() =>
                run(
                  "Anomaly detection",
                  () =>
                    post(base + "/anomalies", {
                      columns: anomalyColumns,
                      contamination
                    }),
                  setAnomalies
                )
              }
            >
              Detect Anomalies
            </button>

            {anomalies && (
              <div className="phase6-result">
                <strong>
                  {anomalies.anomaly_count} unusual rows
                  out of {anomalies.total_rows}
                </strong>

                <p>{anomalies.note}</p>

                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>Row Index</th>
                        <th>Score</th>
                        <th>Values</th>
                      </tr>
                    </thead>

                    <tbody>
                      {anomalies.examples
                        .slice(0, 20)
                        .map((row) => (
                          <tr key={row.row_index}>
                            <td>{row.row_index}</td>

                            <td>
                              {row.anomaly_score}
                            </td>

                            <td>
                              {JSON.stringify(row.values)}
                            </td>
                          </tr>
                        ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </div>

          {/* ================================= */}
          {/* 4. PREDICTIVE ANALYTICS */}
          {/* ================================= */}

          <div className="phase6-card">
            <h3>4. Predictive Analytics</h3>

            <p className="phase6-muted">
              Select the target you want to predict.
              Leave features unchecked to use
              all other columns.
            </p>

            <div className="phase6-controls">
              <label>
                Target

                <select
                  value={target}
                  onChange={(event) => {
                    setTarget(event.target.value);
                    setPrediction(null);
                  }}
                >
                  {columns.map((name) => (
                    <option key={name} value={name}>
                      {name}
                    </option>
                  ))}
                </select>
              </label>

              <label>
                Task

                <select
                  value={task}
                  onChange={(event) =>
                    setTask(event.target.value)
                  }
                >
                  <option value="auto">
                    Auto-detect
                  </option>

                  <option value="regression">
                    Regression
                  </option>

                  <option value="classification">
                    Classification
                  </option>
                </select>
              </label>
            </div>

            <div className="phase6-options">
              {columns
                .filter((name) => name !== target)
                .map((name) => (
                  <label key={name}>
                    <input
                      type="checkbox"
                      checked={features.includes(name)}
                      onChange={() =>
                        toggle(
                          name,
                          features,
                          setFeatures
                        )
                      }
                    />

                    {name}
                  </label>
                ))}
            </div>

            <button
              type="button"
              className="primary-btn"
              disabled={!!loading || !target}
              onClick={() =>
                run(
                  "Model training",
                  () =>
                    post(base + "/predict", {
                      target,
                      features: features.filter(
                        (name) => name !== target
                      ),
                      task
                    }),
                  setPrediction
                )
              }
            >
              Train & Evaluate Model
            </button>

            {prediction && (
              <div className="phase6-result">
                <p>
                  <strong>{prediction.task}</strong>
                  {" · "}
                  Training: {prediction.train_rows}
                  {" · "}
                  Testing: {prediction.test_rows}
                </p>

                <div className="phase6-kpis">
                  {Object.entries(
                    prediction.metrics
                  ).map(([name, value]) => (
                    <article key={name}>
                      <small>{name}</small>
                      <strong>
                        {format(value)}
                      </strong>
                    </article>
                  ))}
                </div>

                <h4>Top Feature Importance</h4>

                <div style={{ height: 290 }}>
                  <ResponsiveContainer
                    width="100%"
                    height="100%"
                  >
                    <BarChart
                      data={
                        prediction.feature_importance
                      }
                      layout="vertical"
                      margin={{
                        left: 45,
                        right: 20
                      }}
                    >
                      <CartesianGrid
                        strokeDasharray="3 3"
                      />

                      <XAxis type="number" />

                      <YAxis
                        type="category"
                        dataKey="feature"
                        width={125}
                      />

                      <Tooltip />

                      <Bar
                        dataKey="importance"
                        fill="#14b8a6"
                      />
                    </BarChart>
                  </ResponsiveContainer>
                </div>

                <p>{prediction.note}</p>
              </div>
            )}
          </div>

          {loading && (
            <p role="status">
              Running {loading}...
            </p>
          )}
        </>
      )}
    </section>
  );
}
