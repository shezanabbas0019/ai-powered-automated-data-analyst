import React, { useState } from "react";

import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend
} from "recharts";

import "./datasetComparison.css";

const API = (
  import.meta.env.VITE_API_URL ||
  "http://127.0.0.1:8000"
).replace(/\/$/, "");

export default function DatasetComparison({
  datasets = []
}) {

  const [baseline, setBaseline] = useState("");
  const [comparison, setComparison] = useState("");
  const [result, setResult] = useState(null);
  const [metric, setMetric] = useState("");
  const [chartType, setChartType] = useState("mean");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");

  const validSelection =
    baseline && comparison &&
    baseline !== comparison;

  async function compare() {

    if (!validSelection) return;

    setBusy("compare");
    setError("");
    setResult(null);

    try {

      const response = await fetch(
        `${API}/comparison/analyze`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json"
          },
          body: JSON.stringify({
            baseline_id: baseline,
            comparison_id: comparison
          })
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          data.detail || "Comparison failed."
        );
      }

      setResult(data);
      setMetric(
        data.statistics[0]?.column || ""
      );

    } catch (err) {

      setError(err.message);

    } finally {

      setBusy("");

    }
  }

  async function exportReport() {

    if (!result || !validSelection) return;

    setBusy("export");
    setError("");

    try {

      const response = await fetch(
        `${API}/comparison/export`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json"
          },
          body: JSON.stringify({
            baseline_id: baseline,
            comparison_id: comparison
          })
        }
      );

      if (!response.ok) {
        throw new Error("Export failed.");
      }

      const blob = await response.blob();
      const url = URL.createObjectURL(blob);

      const link = document.createElement("a");

      link.href = url;
      link.download = "dataset_comparison.xlsx";

      document.body.appendChild(link);
      link.click();
      link.remove();

      setTimeout(
        () => URL.revokeObjectURL(url),
        1000
      );

    } catch (err) {

      setError(err.message);

    } finally {

      setBusy("");

    }
  }

  function formatChange(value) {

    if (value == null) return "N/A";

    return `${value > 0 ? "+" : ""}${value}%`;
  }

  const selectedMetric = result?.statistics.find(
    item => item.column === metric
  );

  const chartData = selectedMetric ? [
    {
      name: metric,
      Baseline:
        selectedMetric[`baseline_${chartType}`],
      Comparison:
        selectedMetric[`comparison_${chartType}`]
    }
  ] : [];

  return (

    <section
      className="panel dc-panel"
      id="dataset-comparison"
    >

      <div className="dc-header">

        <span className="dc-eyebrow">
          COMPARATIVE INTELLIGENCE
        </span>

        <h2>Dataset Comparison</h2>

        <p>
          Compare datasets, measure changes
          and identify meaningful patterns.
        </p>

      </div>

      {error && (
        <div className="dc-error" role="alert">
          {error}
        </div>
      )}

      {datasets.length < 2 && (
        <p>
          Upload at least two datasets
          to begin comparison.
        </p>
      )}

      <div className="dc-select-grid">

        <div className="dc-block">

          <label>Baseline Dataset</label>

          <select
            value={baseline}
            disabled={!!busy}
            onChange={e => {
              setBaseline(e.target.value);
              setResult(null);
              setError("");
            }}
          >

            <option value="">
              Select baseline dataset
            </option>

            {datasets.map(item => (
              <option
                key={item.id}
                value={item.id}
              >
                {item.filename}
              </option>
            ))}

          </select>

        </div>

        <div className="dc-block">

          <label>Comparison Dataset</label>

          <select
            value={comparison}
            disabled={!!busy}
            onChange={e => {
              setComparison(e.target.value);
              setResult(null);
              setError("");
            }}
          >

            <option value="">
              Select comparison dataset
            </option>

            {datasets.map(item => (
              <option
                key={item.id}
                value={item.id}
                disabled={item.id === baseline}
              >
                {item.filename}
              </option>
            ))}

          </select>

        </div>

      </div>

      <div className="dc-actions">

        <button
          className="dc-primary"
          disabled={!validSelection || !!busy}
          onClick={compare}
        >
          {busy === "compare"
            ? "Analyzing..."
            : "✦ Compare Datasets"}
        </button>

        <button
          className="dc-export"
          disabled={!result || !!busy}
          onClick={exportReport}
        >
          {busy === "export"
            ? "Exporting..."
            : "↓ Export Excel"}
        </button>

      </div>

      {result && (

        <>

          <div className="dc-kpis">

            {[
              [
                "Record Change",
                formatChange(result.row_growth)
              ],
              [
                "Common Columns",
                result.common_columns.length
              ],
              [
                "Added Columns",
                result.added_columns.length
              ],
              [
                "Removed Columns",
                result.removed_columns.length
              ]
            ].map(([label, value]) => (

              <article
                className="dc-kpi"
                key={label}
              >

                <small>{label}</small>
                <strong>{value}</strong>

              </article>

            ))}

          </div>

          <div className="dc-block">

            <h3>Data Quality Comparison</h3>

            <div className="dc-table-wrap">

              <table>

                <thead>
                  <tr>
                    <th>Metric</th>
                    <th>{result.baseline_name}</th>
                    <th>{result.comparison_name}</th>
                  </tr>
                </thead>

                <tbody>

                  {[
                    ["Rows", "rows"],
                    ["Columns", "columns"],
                    ["Missing Cells", "missing_cells"],
                    ["Duplicates", "duplicates"],
                    ["Completeness (%)", "completeness"]
                  ].map(([label, key]) => (

                    <tr key={key}>

                      <td>{label}</td>

                      <td>
                        {result.baseline_quality[key]}
                      </td>

                      <td>
                        {result.comparison_quality[key]}
                      </td>

                    </tr>

                  ))}

                </tbody>

              </table>

            </div>

          </div>

          <div className="dc-block">

            <h3>Schema Changes</h3>

            <div className="dc-schema-grid">

              {[
                [
                  "Common Columns",
                  result.common_columns
                ],
                [
                  "Added Columns",
                  result.added_columns
                ],
                [
                  "Removed Columns",
                  result.removed_columns
                ]
              ].map(([label, items]) => (

                <div
                  className="dc-schema-card"
                  key={label}
                >

                  <h4>{label}</h4>

                  {items.length ? items.map(item => (
                    <span
                      className="dc-tag"
                      key={item}
                    >
                      {item}
                    </span>
                  )) : <p>None</p>}

                </div>

              ))}

            </div>

          </div>

          <div className="dc-block">

            <h3>Statistical Comparison</h3>

            {!result.statistics.length ? (

              <p>
                No compatible numeric columns found.
              </p>

            ) : (

              <div className="dc-table-wrap">

                <table>

                  <thead>
                    <tr>
                      <th>Column</th>
                      <th>Baseline Mean</th>
                      <th>Comparison Mean</th>
                      <th>Mean Change</th>
                      <th>Sum Change</th>
                      <th>Drift Score</th>
                      <th>Drift Signal</th>
                    </tr>
                  </thead>

                  <tbody>

                    {result.statistics.map(item => (

                      <tr key={item.column}>

                        <td>{item.column}</td>
                        <td>{item.baseline_mean}</td>
                        <td>{item.comparison_mean}</td>

                        <td>
                          {formatChange(item.mean_change)}
                        </td>

                        <td>
                          {formatChange(item.sum_change)}
                        </td>

                        <td>{item.drift_score}</td>

                        <td>
                          {item.drift_detected
                            ? "Detected"
                            : "Not detected"}
                        </td>

                      </tr>

                    ))}

                  </tbody>

                </table>

              </div>

            )}

          </div>

          {result.statistics.length > 0 && (

            <div className="dc-block">

              <h3>Comparative Visualization</h3>

              <div className="dc-actions">

                <select
                  value={metric}
                  onChange={e =>
                    setMetric(e.target.value)
                  }
                >

                  {result.statistics.map(item => (

                    <option
                      key={item.column}
                      value={item.column}
                    >
                      {item.column}
                    </option>

                  ))}

                </select>

                <select
                  value={chartType}
                  onChange={e =>
                    setChartType(e.target.value)
                  }
                >

                  <option value="mean">Mean</option>
                  <option value="sum">Sum</option>
                  <option value="median">Median</option>
                  <option value="std">
                    Standard Deviation
                  </option>

                </select>

              </div>

              <div className="dc-chart">

                <ResponsiveContainer
                  width="100%"
                  height="100%"
                >

                  <BarChart data={chartData}>

                    <CartesianGrid
                      strokeDasharray="3 3"
                    />

                    <XAxis dataKey="name" />

                    <YAxis />

                    <Tooltip />

                    <Legend />

                    <Bar
                      dataKey="Baseline"
                      fill="#6366f1"
                      radius={[6, 6, 0, 0]}
                    />

                    <Bar
                      dataKey="Comparison"
                      fill="#14b8a6"
                      radius={[6, 6, 0, 0]}
                    />

                  </BarChart>

                </ResponsiveContainer>

              </div>

            </div>

          )}

          <div className="dc-block">

            <h3>Automated Insights</h3>

            {result.insights.map((item, index) => (

              <div
                className="dc-insight"
                key={index}
              >
                ✦ {item}
              </div>

            ))}

          </div>

          <div className="dc-block">

            <h3>Recommendations</h3>

            {result.recommendations.length ? (

              result.recommendations.map(
                (item, index) => (

                  <div
                    className="dc-insight"
                    key={index}
                  >
                    {item}
                  </div>

                )
              )

            ) : (

              <p>No additional recommendations.</p>

            )}

          </div>

        </>

      )}

    </section>

  );
}