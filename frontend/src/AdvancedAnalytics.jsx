
import React, { useEffect, useState } from "react";

const API = (
  import.meta.env.VITE_API_URL ||
  "http://127.0.0.1:8000"
).replace(/\/$/, "");

export default function AdvancedAnalytics({ datasetId }) {
  const [summary, setSummary] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!datasetId) return;

    const controller = new AbortController();

    async function loadSummary() {
      setLoading(true);
      setError("");
      setSummary(null);

      try {
        const response = await fetch(
          `${API}/analytics/${datasetId}/summary`,
          {
            method: "POST",
            headers: {
              "Content-Type": "application/json"
            },
            body: JSON.stringify({
              filters: []
            }),
            signal: controller.signal
          }
        );

        if (!response.ok) {
  const errorBody = await response
    .json()
    .catch(() => ({}));

  const details = errorBody.detail;

  const message =
    typeof details === "string"
      ? details
      : Array.isArray(details)
        ? details.map((item) =>
            `${(item.loc || []).join(".")}: ${item.msg}`
          ).join("; ")
        : JSON.stringify(errorBody);

  throw new Error(
    `Advanced Analytics API ${response.status}: ${message}`
  );
}

        const result = await response.json();

        if (!controller.signal.aborted) {
          setSummary(result);
        }
      } catch (err) {
        if (err.name !== "AbortError") {
          setError(err.message);
        }
      } finally {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      }
    }

    loadSummary();

    return () => controller.abort();
  }, [datasetId]);

  return (
    <section
      id="advanced-analytics"
      className="panel"
    >
      <h2>Phase 4 — Advanced Analytics</h2>

      {loading && <p>Loading analytics...</p>}

      {error && (
        <p style={{ color: "#ef4444" }}>
          {error}
        </p>
      )}

      {summary && (
        <div className="p4-kpis">
          {[
            ["Rows", summary.rows],
            ["Columns", summary.columns],
            ["Missing Cells", summary.missing_cells],
            ["Duplicate Rows", summary.duplicate_rows],
            ["Completeness", `${summary.completeness}%`]
          ].map(([label, value]) => (
            <article className="p4-stat" key={label}>
              <small>{label}</small>
              <strong>{value ?? "—"}</strong>
            </article>
          ))}
        </div>
      )}
    </section>
  );
}
