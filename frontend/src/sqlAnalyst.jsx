import React, { useEffect, useState } from "react";

import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip
} from "recharts";

import "./sqlAnalyst.css";

const API = (
  import.meta.env.VITE_API_URL ||
  "http://127.0.0.1:8000"
).replace(/\/$/, "");

export default function SQLAnalyst({ datasetId }) {

  const [schema, setSchema] = useState(null);
  const [question, setQuestion] = useState("");
  const [sql, setSql] = useState(
    "SELECT * FROM dataset LIMIT 10"
  );

  const [result, setResult] = useState(null);
  const [explanation, setExplanation] = useState("");
  const [history, setHistory] = useState([]);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");

  const [chartX, setChartX] = useState("");
  const [chartY, setChartY] = useState("");

  const base =
    `${API}/sql/${encodeURIComponent(datasetId)}`;


async function request(path, body) {

  const response = await fetch(`${base}/${path}`, {
    method: body ? "POST" : "GET",

    headers: {
      "Content-Type": "application/json"
    },

    credentials: "include",

    ...(body ? {
      body: JSON.stringify(body)
    } : {})
  });

  const data = await response.json();

  if (!response.ok) {
    throw new Error(
      typeof data.detail === "string"
        ? data.detail
        : `Request failed: ${response.status}`
    );
  }

  return data;
}


  useEffect(() => {

    let active = true;

    if (!datasetId) return;

    request("schema")
      .then(data => {
        if (active) setSchema(data);
      })
      .catch(err => {
        if (active) setError(err.message);
      });

    return () => {
      active = false;
    };

  }, [datasetId]);

  async function executeSQL(query) {

    const data = await request("execute", {
      sql: query
    });

    setResult(data);

    setHistory(previous => [
      {
        sql: query,
        time: new Date().toLocaleTimeString()
      },
      ...previous
    ].slice(0, 20));

    const numericColumns = data.columns.filter(
      column => data.rows.some(
        row => typeof row[column] === "number"
      )
    );

    setChartX(data.columns[0] || "");
    setChartY(numericColumns[0] || "");
  }

  async function generateSQL() {

    if (!question.trim()) return;

    setBusy("generate");
    setError("");
    setResult(null);
    setExplanation("");

    try {

      const data = await request("generate", {
        question
      });

      setSql(data.sql);

      await executeSQL(data.sql);

    } catch (err) {

      setError(err.message);

    } finally {

      setBusy("");

    }
  }

  async function runSQL() {

    if (!sql.trim()) return;

    setBusy("execute");
    setError("");
    setResult(null);
    setExplanation("");

    try {

      await executeSQL(sql);

    } catch (err) {

      setError(err.message);

    } finally {

      setBusy("");

    }
  }

  async function explainSQL() {

    setBusy("explain");
    setError("");

    try {

      const data = await request("explain", {
        sql
      });

      setExplanation(data.explanation);

    } catch (err) {

      setError(err.message);

    } finally {

      setBusy("");

    }
  }

  function exportCSV() {

    if (!result) return;

    const escapeCell = value => {

      let text = String(value ?? "");

      // Prevent spreadsheet formula injection.
      if (/^[\s]*[=+\-@]/.test(text)
          && typeof value !== "number") {
        text = "'" + text;
      }

      return `"${text.replace(/"/g, '""')}"`;
    };

    const csv = [
      result.columns.map(escapeCell).join(","),
      ...result.rows.map(row =>
        result.columns.map(
          column => escapeCell(row[column])
        ).join(",")
      )
    ].join("\n");

    const blob = new Blob(
      [csv],
      { type: "text/csv;charset=utf-8;" }
    );

    const url = URL.createObjectURL(blob);

    const link = document.createElement("a");

    link.href = url;
    link.download = "sql_results.csv";

    document.body.appendChild(link);
    link.click();
    link.remove();

    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  const examples = [
    "Count the total number of records",
    "Show the first 10 records",
    "Find the average of a numeric column",
    "Show the highest values in a numeric column"
  ];

  return (

    <section className="panel sql-panel" id="sql-analyst">

      <div className="sql-header">

        <span className="sql-eyebrow">
          INTELLIGENT QUERY ENGINE
        </span>

        <h2>AI SQL Analyst</h2>

        <p>
          Convert natural language into SQL
          and discover insights from your dataset.
        </p>

      </div>

      {error && (
        <div className="sql-error" role="alert">
          {error}
        </div>
      )}

      {schema && (

        <div className="sql-block">

          <h3>Dataset Schema</h3>

          <p>{schema.filename} · {schema.rows} rows</p>

          <div className="sql-columns">

            {schema.columns.map(column => (

              <div
                className="sql-column"
                key={column.name}
              >
                <strong>{column.name}</strong>
                <small>{column.type}</small>
              </div>

            ))}

          </div>

        </div>

      )}

      <div className="sql-block">

        <h3>Ask a Business Question</h3>

        <textarea
          rows={3}
          value={question}
          placeholder="Which category has the highest sales?"
          onChange={event =>
            setQuestion(event.target.value)
          }
        />

        <div className="sql-examples">

          {examples.map(example => (

            <button
              type="button"
              key={example}
              disabled={!!busy}
              onClick={() => setQuestion(example)}
            >
              {example}
            </button>

          ))}

        </div>

        <button
          className="sql-primary"
          disabled={!!busy || !question.trim()}
          onClick={generateSQL}
        >
          {busy === "generate"
            ? "Generating SQL..."
            : "✦ Generate SQL & Analyze"}
        </button>

      </div>

      <div className="sql-block">

        <h3>SQL Query Editor</h3>

        <textarea
          className="sql-editor"
          rows={7}
          value={sql}
          spellCheck={false}
          onChange={event => setSql(event.target.value)}
        />

        <div className="sql-actions">

          <button
            className="sql-primary"
            disabled={!!busy || !sql.trim()}
            onClick={runSQL}
          >
            {busy === "execute"
              ? "Executing..."
              : "▶ Run Query"}
          </button>

          <button
            disabled={!!busy || !sql.trim()}
            onClick={explainSQL}
          >
            {busy === "explain"
              ? "Explaining..."
              : "Explain SQL"}
          </button>

          <button
            onClick={() =>
              navigator.clipboard.writeText(sql)
                .catch(() => setError("Unable to copy SQL."))
            }
          >
            Copy SQL
          </button>

        </div>

      </div>

      {explanation && (

        <div className="sql-block">

          <h3>SQL Explanation</h3>

          <p style={{ whiteSpace: "pre-wrap" }}>
            {explanation}
          </p>

        </div>

      )}

      {result && (

        <>

          <div className="sql-block">

            <div className="sql-result-header">

              <h3>Query Results</h3>

              <button onClick={exportCSV}>
                ↓ Export CSV
              </button>

            </div>

            <p>
              {result.row_count} rows returned
              {result.truncated
                ? " · Limited to first 1,000 rows"
                : ""}
            </p>

            <div className="sql-table-wrap">

              <table>

                <thead>
                  <tr>
                    {result.columns.map(column => (
                      <th key={column}>{column}</th>
                    ))}
                  </tr>
                </thead>

                <tbody>
                  {result.rows.map((row, index) => (

                    <tr key={index}>

                      {result.columns.map(column => (

                        <td key={column}>
                          {String(row[column] ?? "—")}
                        </td>

                      ))}

                    </tr>

                  ))}
                </tbody>

              </table>

            </div>

          </div>

          {chartY && result.rows.length > 0 && (

            <div className="sql-block">

              <h3>Result Visualization</h3>

              <div className="sql-actions">

                <label>
                  X-axis

                  <select
                    value={chartX}
                    onChange={e => setChartX(e.target.value)}
                  >
                    {result.columns.map(column => (
                      <option key={column}>{column}</option>
                    ))}
                  </select>

                </label>

                <label>
                  Y-axis

                  <select
                    value={chartY}
                    onChange={e => setChartY(e.target.value)}
                  >
                    {result.columns.filter(
                      column => result.rows.some(
                        row => typeof row[column] === "number"
                      )
                    ).map(column => (
                      <option key={column}>{column}</option>
                    ))}
                  </select>

                </label>

              </div>

              <p>Displaying up to 50 result rows.</p>

              <div style={{ width: "100%", height: 320 }}>

                <ResponsiveContainer>

                  <BarChart data={result.rows.slice(0, 50)}>

                    <CartesianGrid strokeDasharray="3 3" />

                    <XAxis dataKey={chartX} />

                    <YAxis />

                    <Tooltip />

                    <Bar
                      dataKey={chartY}
                      fill="#14b8a6"
                      radius={[6, 6, 0, 0]}
                    />

                  </BarChart>

                </ResponsiveContainer>

              </div>

            </div>

          )}

        </>

      )}

      <div className="sql-block">

        <h3>Query History</h3>

        {history.length === 0 && (
          <p>No queries executed yet.</p>
        )}

        {history.map((item, index) => (

          <button
            className="sql-history"
            key={index}
            disabled={!!busy}
            onClick={() => setSql(item.sql)}
          >
            <small>{item.time}</small>
            <code>{item.sql}</code>
          </button>

        ))}

      </div>

    </section>

  );
}