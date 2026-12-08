
import React, { useEffect, useState } from "react";
import {
  ResponsiveContainer,
  BarChart, Bar,
  PieChart, Pie, Cell,
  CartesianGrid, XAxis, YAxis,
  Tooltip, Legend
} from "recharts";

const API = (
  import.meta.env.VITE_API_URL ||
  "http://127.0.0.1:8000"
).replace(/\/$/, "");
const COLORS = [
  "#14b8a6", "#60a5fa", "#f59e0b",
  "#a78bfa", "#f472b6", "#34d399"
];

async function getJSON(url, options = {}) {
  const response = await fetch(url, options);
  const result = await response.json();

  if (!response.ok) {
    throw new Error(
      typeof result.detail === "string"
        ? result.detail
        : "Analytics request failed"
    );
  }
  return result;
}

function StatCard({ label, value, detail }) {
  return (
    <article className="p4-stat">
      <small>{label}</small>
      <strong>{value}</strong>
      <span>{detail}</span>
    </article>
  );
}

function formatNumber(value) {
  if (typeof value !== "number" || !Number.isFinite(value)) {
    return "—";
  }
  return value.toLocaleString(undefined, {
    maximumFractionDigits: 2
  });
}

export default function Phase4Dashboard({ datasetId }) {
  const [profile, setProfile] = useState(null);
  const [column, setColumn] = useState("");
  const [kind, setKind] = useState("frequency");
  const [view, setView] = useState("bar");
  const [chartRows, setChartRows] = useState([]);
  const [loading, setLoading] = useState(false);
  const [chartLoading, setChartLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!datasetId) return;

    const controller = new AbortController();
    setProfile(null);
    setColumn("");
    setChartRows([]);
    setError("");
    setLoading(true);

    getJSON(
      `${API}/datasets/${datasetId}/advanced-profile`,
      { signal: controller.signal }
    )
      .then(result => {
        if (!controller.signal.aborted) {
          setProfile(result);
        }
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

  const columns = Array.isArray(profile?.column_profiles)
    ? profile.column_profiles
    : [];

  const selectedColumn = columns.find(c => c.name === column);
  const stats = selectedColumn?.statistics || {};

  const totalRows = Number(profile?.rows || 0);
  const totalColumns = Number(profile?.columns || 0);
  const missing = Number(profile?.missing_cells || 0);
  const duplicates = Number(profile?.duplicate_rows || 0);
  const totalCells = totalRows * totalColumns;

  const completeness = totalCells
    ? ((totalCells - missing) / totalCells * 100).toFixed(1)
    : "0.0";

  async function generateChart() {
    if (!column) return;

    setChartLoading(true);
    setError("");
    setChartRows([]);

    try {
      const result = await getJSON(
        `${API}/datasets/${datasetId}/eda` +
        `?column=${encodeURIComponent(column)}` +
        `&kind=${kind}`
      );

      const rows = Array.isArray(result)
        ? result
        : Array.isArray(result?.data)
          ? result.data
          : [];

      setChartRows(rows);
    } catch (err) {
      setError(err.message);
    } finally {
      setChartLoading(false);
    }
  }

  const numericStats = [
    ["Mean", stats.mean],
    ["Median", stats.median],
    ["Minimum", stats.min],
    ["Maximum", stats.max],
    ["Std. Deviation", stats.std],
    ["IQR Outliers", selectedColumn?.iqr_outliers]
  ];

  return (
    <div className="phase4-dashboard" id="dashboard">
      <section className="panel">
        <div className="section-heading">
          <h2>Interactive Analytics Dashboard</h2>
          <span>Phase 4</span>
        </div>

        {loading && <p>Loading dashboard...</p>}
        {error && (
          <div className="alert error" role="alert">
            {error}
          </div>
        )}

        {profile && (
          <>
            <div className="p4-kpis">
              <StatCard
                label="Total Rows"
                value={totalRows.toLocaleString()}
                detail="Dataset records"
              />
              <StatCard
                label="Columns"
                value={totalColumns}
                detail="Dataset attributes"
              />
              <StatCard
                label="Completeness"
                value={`${completeness}%`}
                detail="Non-missing cells"
              />
              <StatCard
                label="Missing Cells"
                value={missing.toLocaleString()}
                detail="Null values"
              />
              <StatCard
                label="Duplicate Rows"
                value={duplicates.toLocaleString()}
                detail="Exact duplicates"
              />
            </div>

            <h3>Data Quality by Column</h3>
            <div className="chart-container">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={columns.map(c => ({
                    name: c.name,
                    missing: Number(c.missing_pct || 0)
                  }))}
                  margin={{ bottom: 20 }}
                >
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis
                    dataKey="name"
                    hide={columns.length > 8}
                  />
                  <YAxis domain={[0, 100]} />
                  <Tooltip />
                  <Bar
                    dataKey="missing"
                    name="Missing %"
                    fill="#f59e0b"
                  />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </>
        )}
      </section>

      <section className="panel">
        <div className="section-heading">
          <h2>Interactive Chart Builder</h2>
          <span>Explore individual columns</span>
        </div>

        <div className="controls-grid">
          <label>
            Dataset Column
            <select
              value={column}
              onChange={e => {
                setColumn(e.target.value);
                setChartRows([]);
              }}
            >
              <option value="">Select a column</option>
              {columns.map(c => (
                <option key={c.name} value={c.name}>
                  {c.name}
                </option>
              ))}
            </select>
          </label>

          <label>
            Analysis Type
            <select
              value={kind}
              onChange={e => {
                setKind(e.target.value);
                setChartRows([]);
              }}
            >
              <option value="frequency">Frequency</option>
              <option value="histogram">Histogram</option>
              <option value="boxplot">Boxplot Statistics</option>
            </select>
          </label>

          {kind === "frequency" && (
            <label>
              Visualization
              <select
                value={view}
                onChange={e => setView(e.target.value)}
              >
                <option value="bar">Bar Chart</option>
                <option value="pie">Pie Chart</option>
              </select>
            </label>
          )}
        </div>

        <button
          className="primary-btn"
          onClick={generateChart}
          disabled={!column || chartLoading}
        >
          {chartLoading ? "Generating..." : "Generate Chart"}
        </button>

        {kind === "boxplot" && chartRows.length > 0 && (
          <div className="p4-kpis">
            {Object.entries(chartRows[0]).map(([key, value]) => (
              <StatCard
                key={key}
                label={key}
                value={formatNumber(value)}
                detail="Boxplot summary"
              />
            ))}
          </div>
        )}

        {kind !== "boxplot" && chartRows.length > 0 && (
          <div className="chart-container">
            <ResponsiveContainer width="100%" height="100%">
              {view === "pie" && kind === "frequency" ? (
                <PieChart>
                  <Pie
                    data={chartRows}
                    dataKey="value"
                    nameKey="name"
                    outerRadius={110}
                    label
                  >
                    {chartRows.map((_, i) => (
                      <Cell
                        key={i}
                        fill={COLORS[i % COLORS.length]}
                      />
                    ))}
                  </Pie>
                  <Tooltip />
                  <Legend />
                </PieChart>
              ) : (
                <BarChart data={chartRows}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis
                    dataKey="name"
                    hide={chartRows.length > 10}
                  />
                  <YAxis />
                  <Tooltip />
                  <Bar dataKey="value" fill="#14b8a6" />
                </BarChart>
              )}
            </ResponsiveContainer>
          </div>
        )}

        {selectedColumn && (
          <>
            <h3>Selected Column Insights</h3>
            <div className="p4-kpis">
              <StatCard
                label="Data Type"
                value={selectedColumn.dtype || "—"}
                detail="Detected column type"
              />
              <StatCard
                label="Unique Values"
                value={selectedColumn.unique ?? 0}
                detail="Distinct values"
              />
              <StatCard
                label="Missing Values"
                value={selectedColumn.missing ?? 0}
                detail="Null entries"
              />
            </div>

            {Object.keys(stats).length > 0 && (
              <>
                <h3>Numeric Statistics</h3>
                <div className="p4-kpis">
                  {numericStats.map(([label, value]) => (
                    <StatCard
                      key={label}
                      label={label}
                      value={formatNumber(value)}
                      detail="Column analysis"
                    />
                  ))}
                </div>
              </>
            )}
          </>
        )}
      </section>
    </div>
  );
}
