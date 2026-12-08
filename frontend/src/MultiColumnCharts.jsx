
import React, { useEffect, useState } from "react";

import {
  ResponsiveContainer,
  BarChart,
  Bar,
  LineChart,
  Line,
  AreaChart,
  Area,
  ScatterChart,
  Scatter,
  PieChart,
  Pie,
  Cell,
  CartesianGrid,
  XAxis,
  YAxis,
  Tooltip,
  Legend
} from "recharts";

import "./multiColumnCharts.css";

const API = (
  import.meta.env.VITE_API_URL ||
  "http://127.0.0.1:8000"
).replace(/\/$/, "");

const COLORS = [
  "#0d9488",
  "#2563eb",
  "#ea580c",
  "#9333ea",
  "#db2777",
  "#65a30d",
  "#0891b2",
  "#b45309"
];

const chartTypes = [
  "bar",
  "line",
  "area",
  "scatter",
  "pie",
  "histogram"
];

async function request(path, options = {}) {
  const response = await fetch(API + path, options);

  const data = await response
    .json()
    .catch(() => ({}));

  if (!response.ok) {
    const detail = data.detail;

    throw new Error(
      typeof detail === "string"
        ? detail
        : JSON.stringify(detail || data)
    );
  }

  return data;
}

function exportCSV(rows) {
  if (!rows.length) return;

  const columns = [
    ...new Set(
      rows.flatMap(row => Object.keys(row))
    )
  ];

  const quote = value =>
    '"' +
    String(value ?? "").replaceAll('"', '""') +
    '"';

  const csv = [
    columns.map(quote).join(","),
    ...rows.map(row =>
      columns
        .map(column => quote(row[column]))
        .join(",")
    )
  ].join("\r\n");

  const blob = new Blob(
    [csv],
    { type: "text/csv;charset=utf-8" }
  );

  const url = URL.createObjectURL(blob);

  const anchor = document.createElement("a");

  anchor.href = url;
  anchor.download = "multi_column_chart.csv";
  anchor.click();

  URL.revokeObjectURL(url);
}

export default function MultiColumnCharts({
  datasetId
}) {
  const [columns, setColumns] = useState([]);
  const [type, setType] = useState("bar");
  const [x, setX] = useState("");
  const [ys, setYs] = useState([]);

  const [aggregation, setAggregation] =
    useState("sum");

  const [topN, setTopN] = useState(30);

  const [filterColumn, setFilterColumn] =
    useState("");

  const [filterValue, setFilterValue] =
    useState("");

  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  // Load actual dataset column metadata.
  useEffect(() => {
    let active = true;

    setColumns([]);
    setX("");
    setYs([]);
    setResult(null);
    setError("");

    if (!datasetId) return;

    request(
      `/chart-builder/${encodeURIComponent(datasetId)}/columns`
    )
      .then(data => {
        if (!active) return;

        const cols = data.columns || [];

        setColumns(cols);

        const defaultX =
          cols.find(c => c.type !== "numeric")
            ?.name ||
          cols[0]?.name ||
          "";

        setX(defaultX);

        const firstNumeric = cols.find(
          c =>
            c.type === "numeric" &&
            c.name !== defaultX
        );

        setYs(
          firstNumeric
            ? [firstNumeric.name]
            : []
        );
      })
      .catch(err => {
        if (active) {
          setError(err.message);
        }
      });

    return () => {
      active = false;
    };
  }, [datasetId]);

  const numeric = columns.filter(
    c => c.type === "numeric" && c.name !== x
  );

  const singleY = ["pie", "scatter"].includes(type);

  const series = result?.series || [];
  const data = result?.data || [];

  function selectY(name) {
    setResult(null);

    if (singleY) {
      setYs([name]);
      return;
    }

    setYs(current =>
      current.includes(name)
        ? current.filter(value => value !== name)
        : [...current, name].slice(0, 8)
    );
  }

  async function generate(event) {
    event.preventDefault();

    setError("");
    setResult(null);
    setLoading(true);

    try {
      const payload = {
        chart_type: type,
        x,

        y:
          type === "histogram"
            ? []
            : singleY
              ? ys.slice(0, 1)
              : ys,

        aggregation,

        top_n: Number(topN),

        filters:
          filterColumn && filterValue.trim()
            ? [
                {
                  column: filterColumn,
                  values: filterValue
                    .split(",")
                    .map(value => value.trim())
                    .filter(Boolean)
                }
              ]
            : []
      };

      const response = await request(
        `/chart-builder/${encodeURIComponent(datasetId)}/generate`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json"
          },
          body: JSON.stringify(payload)
        }
      );

      setResult(response);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  function drawChart() {
    if (!data.length) {
      return <p>No chart data for this selection.</p>;
    }

    const axes = (
      <>
        <CartesianGrid strokeDasharray="3 3" />
        <XAxis
          dataKey="name"
          tick={{ fontSize: 11 }}
        />
        <YAxis />
        <Tooltip />
        <Legend />
      </>
    );

    // PIE CHART
    if (type === "pie") {
      return (
        <PieChart>
          <Tooltip />
          <Legend />

          <Pie
            data={data}
            nameKey="name"
            dataKey={series[0]}
            outerRadius={125}
            label
          >
            {data.map((_, index) => (
              <Cell
                key={index}
                fill={
                  COLORS[index % COLORS.length]
                }
              />
            ))}
          </Pie>
        </PieChart>
      );
    }

    // SCATTER CHART
    if (type === "scatter") {
      return (
        <ScatterChart>
          <CartesianGrid
            strokeDasharray="3 3"
          />

          <XAxis
            type="number"
            dataKey={x}
            name={x}
          />

          <YAxis
            type="number"
            dataKey={series[0]}
            name={series[0]}
          />

          <Tooltip
            cursor={{
              strokeDasharray: "3 3"
            }}
          />

          <Legend />

          <Scatter
            name={`${x} vs ${series[0]}`}
            data={data}
            fill={COLORS[0]}
          />
        </ScatterChart>
      );
    }

    // LINE CHART
    if (type === "line") {
      return (
        <LineChart data={data}>
          {axes}

          {series.map((name, index) => (
            <Line
              key={name}
              dataKey={name}
              stroke={
                COLORS[index % COLORS.length]
              }
              dot={false}
              connectNulls
            />
          ))}
        </LineChart>
      );
    }

    // AREA CHART
    if (type === "area") {
      return (
        <AreaChart data={data}>
          {axes}

          {series.map((name, index) => (
            <Area
              key={name}
              dataKey={name}
              stroke={
                COLORS[index % COLORS.length]
              }
              fill={
                COLORS[index % COLORS.length]
              }
              fillOpacity={0.12}
              connectNulls
            />
          ))}
        </AreaChart>
      );
    }

    // BAR CHART AND HISTOGRAM
    return (
      <BarChart data={data}>
        {axes}

        {series.map((name, index) => (
          <Bar
            key={name}
            dataKey={name}
            fill={
              COLORS[index % COLORS.length]
            }
          />
        ))}
      </BarChart>
    );
  }

  return (
    <section
      className="panel mc-panel"
      id="multi-column-charts"
    >
      <div className="section-heading">
        <h2>
          Multi-Column Chart Builder
        </h2>

        <span>Interactive visualization</span>
      </div>

      <p className="muted">
        Choose an X-axis and up to 8 numeric columns.
        Charts use your selected dataset, not sample data.
      </p>

      <form onSubmit={generate}>
        <div className="mc-grid">

          {/* CHART TYPE */}
          <label>
            Chart type

            <select
              value={type}
              onChange={event => {
                const nextType = event.target.value;

                setType(nextType);
                setResult(null);

                setYs(current =>
                  ["pie", "scatter"].includes(nextType)
                    ? current.slice(0, 1)
                    : current
                );
              }}
            >
              {chartTypes.map(chartType => (
                <option
                  key={chartType}
                  value={chartType}
                >
                  {chartType[0].toUpperCase() +
                    chartType.slice(1)}
                </option>
              ))}
            </select>
          </label>

          {/* X AXIS */}
          <label>
            X-axis

            <select
              value={x}
              onChange={event => {
                const nextX = event.target.value;

                setX(nextX);

                setYs(current =>
                  current.filter(
                    name => name !== nextX
                  )
                );

                setResult(null);
              }}
            >
              {columns.map(column => (
                <option
                  key={column.name}
                  value={column.name}
                >
                  {column.name} ({column.type})
                </option>
              ))}
            </select>
          </label>

          {/* AGGREGATION */}
          <label>
            Aggregation

            <select
              value={aggregation}
              onChange={event =>
                setAggregation(event.target.value)
              }
              disabled={
                ["scatter", "histogram"].includes(type)
              }
            >
              {[
                "sum",
                "mean",
                "count",
                "min",
                "max"
              ].map(value => (
                <option
                  key={value}
                  value={value}
                >
                  {value === "mean"
                    ? "Average"
                    : value}
                </option>
              ))}
            </select>
          </label>

          {/* MAX GROUPS */}
          <label>
            Maximum groups

            <input
              type="number"
              min="2"
              max="100"
              value={topN}
              onChange={event =>
                setTopN(event.target.value)
              }
              disabled={
                ["scatter", "histogram"].includes(type)
              }
            />
          </label>

          {/* FILTER COLUMN */}
          <label>
            Filter column (optional)

            <select
              value={filterColumn}
              onChange={event =>
                setFilterColumn(event.target.value)
              }
            >
              <option value="">
                No filter
              </option>

              {columns.map(column => (
                <option
                  key={column.name}
                  value={column.name}
                >
                  {column.name}
                </option>
              ))}
            </select>
          </label>

          {/* FILTER VALUES */}
          <label>
            Filter values (comma-separated)

            <input
              value={filterValue}
              onChange={event =>
                setFilterValue(event.target.value)
              }
              placeholder="e.g. East, West"
              disabled={!filterColumn}
            />
          </label>
        </div>

        {/* Y AXIS COLUMNS */}
        {type !== "histogram" && (
          <fieldset className="mc-series">
            <legend>
              {singleY
                ? "Select one Y-axis column"
                : "Select Y-axis columns (up to 8)"}
            </legend>

            {numeric.length ? (
              numeric.map(column => (
                <label key={column.name}>
                  <input
                    type={
                      singleY
                        ? "radio"
                        : "checkbox"
                    }
                    name={
                      singleY
                        ? "mc-y"
                        : undefined
                    }
                    checked={ys.includes(column.name)}
                    onChange={() =>
                      selectY(column.name)
                    }
                  />

                  {column.name}
                </label>
              ))
            ) : (
              <p>
                No eligible numeric Y-axis columns.
              </p>
            )}
          </fieldset>
        )}

        {error && (
          <p
            className="mc-error"
            role="alert"
          >
            {error}
          </p>
        )}

        <div className="mc-actions">
          <button
            type="submit"
            className="primary-btn"
            disabled={
              loading ||
              !x ||
              (
                type !== "histogram" &&
                !ys.length
              )
            }
          >
            {loading
              ? "Generating..."
              : "Generate Multi-Column Chart"}
          </button>

          <button
            type="button"
            disabled={!data.length}
            onClick={() => exportCSV(data)}
          >
            Export Chart Data CSV
          </button>
        </div>
      </form>

      {/* GENERATED VISUALIZATION */}
      {result && (
        <>
          <p className="muted">
            {result.note} · {result.rows_used} rows used
          </p>

          {data.length > 0 ? (
            <div className="mc-chart">
              <ResponsiveContainer
                width="100%"
                height="100%"
              >
                {drawChart()}
              </ResponsiveContainer>
            </div>
          ) : (
            <p>
              No chart data for this selection.
            </p>
          )}
        </>
      )}
    </section>
  );
}
