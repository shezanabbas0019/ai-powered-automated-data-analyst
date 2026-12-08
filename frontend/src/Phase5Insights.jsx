
import React, { useEffect, useState } from "react";

const API = (
  import.meta.env.VITE_API_URL ||
  "http://127.0.0.1:8000"
).replace(/\/$/, "");

async function getData(path, signal) {
  const response = await fetch(`${API}${path}`, { signal });
  const data = await response.json();

  if (!response.ok) {
    throw new Error(
      typeof data.detail === "string"
        ? data.detail
        : "Request failed"
    );
  }

  return data;
}

export default function Phase5Insights({ datasetId }) {
  const [insights, setInsights] = useState(null);
  const [anomalies, setAnomalies] = useState(null);
  const [charts, setCharts] = useState([]);
  const [summary, setSummary] = useState("");
  const [contamination, setContamination] = useState(0.05);
  const [loading, setLoading] = useState(false);
  const [anomalyLoading, setAnomalyLoading] = useState(false);
  const [aiLoading, setAiLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!datasetId) return;

    const controller = new AbortController();

    setInsights(null);
    setAnomalies(null);
    setCharts([]);
    setSummary("");
    setError("");
    setLoading(true);

    Promise.all([
      getData(
        `/datasets/${datasetId}/insights`,
        controller.signal
      ),
      getData(
        `/datasets/${datasetId}/chart-recommendations`,
        controller.signal
      )
    ])
      .then(([insightResult, chartResult]) => {
        if (controller.signal.aborted) return;

        setInsights(insightResult);
        setCharts(
          Array.isArray(chartResult.recommendations)
            ? chartResult.recommendations
            : []
        );
      })
      .catch(err => {
        if (err.name !== "AbortError") {
          setError(err.message);
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      });

    return () => controller.abort();
  }, [datasetId]);

  async function runAnomalyDetection() {
    setAnomalyLoading(true);
    setError("");

    try {
      const result = await getData(
        `/datasets/${datasetId}/anomalies` +
        `?contamination=${contamination}`
      );

      setAnomalies(result);
    } catch (err) {
      setError(err.message);
    } finally {
      setAnomalyLoading(false);
    }
  }

  async function generateAISummary() {
    setAiLoading(true);
    setError("");
    setSummary("");

    try {
      const result = await getData(
        `/datasets/${datasetId}/ai-summary`
      );

      setSummary(result.summary || "No summary generated.");
    } catch (err) {
      setError(err.message);
    } finally {
      setAiLoading(false);
    }
  }

  const insightList = Array.isArray(insights?.insights)
    ? insights.insights
    : [];

  const recommendations = Array.isArray(
    insights?.recommendations
  )
    ? insights.recommendations
    : [];

  return (
    <div className="phase5-insights" id="ai-insights">

      <section className="panel">
        <div className="section-heading">
          <h2>AI-Powered Intelligent Insights</h2>
          <span>Phase 5</span>
        </div>

        {loading && <p>Analyzing dataset...</p>}

        {error && (
          <div className="alert error" role="alert">
            {error}
          </div>
        )}

        {insights && (
          <div className="p4-kpis">
            {[
              ["Rows", insights.rows],
              ["Columns", insights.columns],
              ["Completeness", `${insights.completeness}%`],
              ["Missing Cells", insights.missing_cells],
              ["Duplicates", insights.duplicate_rows]
            ].map(([label, value]) => (
              <article className="p4-stat" key={label}>
                <small>{label}</small>
                <strong>{value}</strong>
              </article>
            ))}
          </div>
        )}

        <h3>Automatically Generated Insights</h3>

        {insightList.length === 0 && !loading && (
          <p className="muted">No insights available.</p>
        )}

        <div className="insight-grid">
          {insightList.map((item, index) => (
            <article
              className="insight-card"
              key={index}
            >
              <span className="insight-type">
                {item.type}
              </span>
              <h4>{item.title}</h4>
              <p>{item.message}</p>
            </article>
          ))}
        </div>
      </section>

      <section className="panel">
        <div className="section-heading">
          <h2>Data Quality Recommendations</h2>
          <span>Actionable suggestions</span>
        </div>

        {recommendations.length === 0 ? (
          <p className="muted">
            No specific data quality recommendations.
          </p>
        ) : (
          <ul>
            {recommendations.map((item, index) => (
              <li key={index}>{item}</li>
            ))}
          </ul>
        )}
      </section>

      <section className="panel">
        <div className="section-heading">
          <h2>ML Anomaly Detection</h2>
          <span>Isolation Forest</span>
        </div>

        <p className="muted">
          Detect unusual records in numeric data. Results
          are potential anomalies, not confirmed errors.
        </p>

        <div className="controls">
          <label htmlFor="contamination">
            Expected anomaly proportion
          </label>
          <select
            id="contamination"
            value={contamination}
            onChange={e =>
              setContamination(Number(e.target.value))
            }
          >
            <option value={0.01}>1%</option>
            <option value={0.03}>3%</option>
            <option value={0.05}>5%</option>
            <option value={0.1}>10%</option>
          </select>

          <button
            className="primary-btn"
            disabled={anomalyLoading}
            onClick={runAnomalyDetection}
          >
            {anomalyLoading
              ? "Detecting..."
              : "Detect Anomalies"}
          </button>
        </div>

        {anomalies && (
          <>
            <div className="p4-kpis">
              <article className="p4-stat">
                <small>Potential Anomalies</small>
                <strong>{anomalies.anomaly_count}</strong>
              </article>

              <article className="p4-stat">
                <small>Anomaly Percentage</small>
                <strong>
                  {anomalies.anomaly_percentage}%
                </strong>
              </article>
            </div>

            <p className="muted">{anomalies.message}</p>

            {Array.isArray(anomalies.sample) &&
              anomalies.sample.length > 0 && (
                <>
                  <h3>Sample Anomalous Records</h3>
                  <div className="table-wrap">
                    <table>
                      <thead>
                        <tr>
                          <th>Row Position</th>
                          <th>Values</th>
                        </tr>
                      </thead>
                      <tbody>
                        {anomalies.sample.map((item, i) => (
                          <tr key={i}>
                            <td>{item.row_position}</td>
                            <td>
                              <pre className="json-preview">
                                {JSON.stringify(
                                  item.values,
                                  null,
                                  2
                                )}
                              </pre>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </>
              )}
          </>
        )}
      </section>

      <section className="panel">
        <div className="section-heading">
          <h2>Smart Chart Recommendations</h2>
          <span>Automatic selection</span>
        </div>

        <div className="insight-grid">
          {charts.map((item, index) => (
            <article className="insight-card" key={index}>
              <span className="insight-type">
                {item.chart}
              </span>
              <h4>
                {(item.columns || []).join(" vs ")}
              </h4>
              <p>{item.reason}</p>
            </article>
          ))}
        </div>
      </section>

      <section className="panel">
        <div className="section-heading">
          <h2>AI Executive Summary</h2>
          <span>Local Ollama LLM</span>
        </div>

        <p className="muted">
          Generate a written explanation of calculated
          insights using your local language model.
        </p>

        <button
          className="primary-btn"
          disabled={aiLoading}
          onClick={generateAISummary}
        >
          {aiLoading
            ? "Generating Summary..."
            : "Generate AI Summary"}
        </button>

        {summary && (
          <div className="answer-box">
            <h3>AI Analysis</h3>
            <p style={{ whiteSpace: "pre-wrap" }}>
              {summary}
            </p>
          </div>
        )}
      </section>
    </div>
  );
}
