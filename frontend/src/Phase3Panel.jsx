
import React, { useEffect, useState } from "react";
import {
  BarChart, Bar, XAxis, YAxis,
  CartesianGrid, Tooltip, ResponsiveContainer
} from "recharts";

const API = (
  import.meta.env.VITE_API_URL ||
  "http://127.0.0.1:8000"
).replace(/\/$/, "");

export default function Phase3Panel({ datasetId, onCleaned }) {
  const [profile, setProfile] = useState(null);
  const [numeric, setNumeric] = useState("median");
  const [categorical, setCategorical] = useState("mode");
  const [outliers, setOutliers] = useState("none");
  const [removeDuplicates, setRemoveDuplicates] = useState(true);

  const [column, setColumn] = useState("");
  const [kind, setKind] = useState("frequency");
  const [chartData, setChartData] = useState([]);
  const [cleanLog, setCleanLog] = useState([]);

  const [loading, setLoading] = useState(false);
  const [chartLoading, setChartLoading] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  useEffect(() => {
    if (!datasetId) return;
    const controller = new AbortController();

    setProfile(null);
    setChartData([]);
    setColumn("");
    setError("");
    setSuccess("");

    async function loadProfile() {
      try {
        const response = await fetch(
          `${API}/datasets/${datasetId}/advanced-profile`,
          { signal: controller.signal }
        );
        const result = await response.json();

        if (!response.ok) {
          throw new Error(result.detail || "Profiling failed");
        }

        if (!controller.signal.aborted) {
          setProfile(result);
        }
      } catch (err) {
        if (err.name !== "AbortError") {
          setError(err.message);
        }
      }
    }

    loadProfile();
    return () => controller.abort();
  }, [datasetId]);

  async function applyCleaning() {
    setLoading(true);
    setError("");
    setSuccess("");

    try {
      const response = await fetch(
        `${API}/datasets/${datasetId}/clean`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            numeric_strategy: numeric,
            categorical_strategy: categorical,
            outlier_strategy: outliers,
            remove_duplicates: removeDuplicates
          })
        }
      );

      const result = await response.json();

      if (!response.ok) {
        throw new Error(
          typeof result.detail === "string"
            ? result.detail
            : "Cleaning failed"
        );
      }

      setCleanLog(
        Array.isArray(result.cleaning_log)
          ? result.cleaning_log
          : []
      );

      setSuccess("Cleaned dataset saved successfully.");

      if (onCleaned) {
        await onCleaned(result);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function generateEDA() {
    if (!column) return;

    setChartLoading(true);
    setError("");
    setChartData([]);

    try {
      const response = await fetch(
        `${API}/datasets/${datasetId}/eda` +
        `?column=${encodeURIComponent(column)}` +
        `&kind=${kind}`
      );

      const result = await response.json();

      if (!response.ok) {
        throw new Error(result.detail || "EDA failed");
      }

      setChartData(
        Array.isArray(result.data) ? result.data : []
      );
    } catch (err) {
      setError(err.message);
    } finally {
      setChartLoading(false);
    }
  }

  const columns = Array.isArray(profile?.column_profiles)
    ? profile.column_profiles
    : [];

  return (
    <div className="phase3-panel">
      {error && (
        <div className="alert error" role="alert">
          {error}
        </div>
      )}

      {success && (
        <div className="alert success" role="status">
          {success}
        </div>
      )}

      <section className="panel" id="profiling">
        <div className="section-heading">
          <h2>Advanced Data Profiling</h2>
          <span>Column-level analysis</span>
        </div>

        {!profile ? (
          <p className="muted">Loading profile...</p>
        ) : (
          <>
            <div className="stats">
              <article>
                <small>Total Rows</small>
                <strong>{profile.rows ?? 0}</strong>
              </article>
              <article>
                <small>Columns</small>
                <strong>{profile.columns ?? 0}</strong>
              </article>
              <article>
                <small>Missing Cells</small>
                <strong>{profile.missing_cells ?? 0}</strong>
              </article>
              <article>
                <small>Duplicates</small>
                <strong>{profile.duplicate_rows ?? 0}</strong>
              </article>
            </div>

            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Column</th>
                    <th>Type</th>
                    <th>Missing</th>
                    <th>Missing %</th>
                    <th>Unique</th>
                    <th>Outliers</th>
                    <th>Mean</th>
                    <th>Median</th>
                  </tr>
                </thead>
                <tbody>
                  {columns.map(c => (
                    <tr key={c.name}>
                      <td>{c.name}</td>
                      <td>{c.dtype}</td>
                      <td>{c.missing}</td>
                      <td>{c.missing_pct}%</td>
                      <td>{c.unique}</td>
                      <td>{c.iqr_outliers ?? "—"}</td>
                      <td>
                        {typeof c.statistics?.mean === "number"
                          ? c.statistics.mean.toFixed(2)
                          : "—"}
                      </td>
                      <td>
                        {typeof c.statistics?.median === "number"
                          ? c.statistics.median.toFixed(2)
                          : "—"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </section>

      <section className="panel" id="cleaning">
        <div className="section-heading">
          <h2>Automated Data Cleaning</h2>
          <span>Phase 3</span>
        </div>

        <p className="muted">
          Choose your cleaning methods. A new dataset will be
          saved without modifying the original.
        </p>

        <div className="controls-grid">
          <label>
            Numeric Missing Values
            <select
              value={numeric}
              onChange={e => setNumeric(e.target.value)}
            >
              <option value="median">Median</option>
              <option value="mean">Mean</option>
              <option value="zero">Zero</option>
              <option value="none">No Change</option>
            </select>
          </label>

          <label>
            Categorical Missing Values
            <select
              value={categorical}
              onChange={e => setCategorical(e.target.value)}
            >
              <option value="mode">Mode</option>
              <option value="unknown">Unknown</option>
              <option value="none">No Change</option>
            </select>
          </label>

          <label>
            Outlier Treatment
            <select
              value={outliers}
              onChange={e => setOutliers(e.target.value)}
            >
              <option value="none">No Change</option>
              <option value="cap_iqr">Cap Using IQR</option>
              <option value="remove_iqr">Remove Outlier Rows</option>
            </select>
          </label>

          <label className="checkbox-label">
            <input
              type="checkbox"
              checked={removeDuplicates}
              onChange={e =>
                setRemoveDuplicates(e.target.checked)
              }
            />
            Remove Exact Duplicate Rows
          </label>
        </div>

        <button
          className="primary-btn"
          disabled={loading}
          onClick={applyCleaning}
        >
          {loading
            ? "Cleaning Dataset..."
            : "Clean & Save New Dataset"}
        </button>

        {cleanLog.length > 0 && (
          <div className="log-box">
            <h3>Cleaning Log</h3>
            <ul>
              {cleanLog.map((entry, index) => (
                <li key={index}>{entry}</li>
              ))}
            </ul>
          </div>
        )}
      </section>

      <section className="panel" id="eda">
        <div className="section-heading">
          <h2>Exploratory Data Analysis</h2>
          <span>Interactive visualizations</span>
        </div>

        <div className="controls">
          <select
            value={column}
            onChange={e => {
              setColumn(e.target.value);
              setChartData([]);
            }}
          >
            <option value="">Select Column</option>
            {columns.map(c => (
              <option key={c.name} value={c.name}>
                {c.name}
              </option>
            ))}
          </select>

          <select
            value={kind}
            onChange={e => {
              setKind(e.target.value);
              setChartData([]);
            }}
          >
            <option value="frequency">Frequency Chart</option>
            <option value="histogram">Histogram</option>
            <option value="boxplot">Boxplot Statistics</option>
          </select>

          <button
            onClick={generateEDA}
            disabled={!column || chartLoading}
          >
            {chartLoading ? "Generating..." : "Generate EDA"}
          </button>
        </div>

        {kind === "boxplot" && chartData.length > 0 && (
          <div className="stats">
            {Object.entries(chartData[0]).map(([key, value]) => (
              <article key={key}>
                <small>{key.toUpperCase()}</small>
                <strong>
                  {typeof value === "number"
                    ? value.toFixed(2)
                    : String(value ?? "—")}
                </strong>
              </article>
            ))}
          </div>
        )}

        {kind !== "boxplot" && chartData.length > 0 && (
          <div className="chart-container">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis
                  dataKey="name"
                  hide={chartData.length > 10}
                />
                <YAxis />
                <Tooltip />
                <Bar dataKey="value" fill="#14b8a6" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </section>
    </div>
  );
}
