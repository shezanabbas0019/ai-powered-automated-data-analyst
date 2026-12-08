import React, { useEffect, useState } from "react";
import "./businessReports.css";

const API = (
  import.meta.env.VITE_API_URL ||
  "http://127.0.0.1:8000"
).replace(/\/$/, "");

export default function BusinessReports({ datasetId }) {
  const [report, setReport] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [downloading, setDownloading] = useState("");

  const base = `${API}/business-reports/${encodeURIComponent(datasetId)}`;

  useEffect(() => {
    if (!datasetId) return;

    const controller = new AbortController();

    setLoading(true);
    setReport(null);
    setError("");

    fetch(`${base}/summary`, {
      signal: controller.signal
    })
      .then(async (response) => {
        if (!response.ok) {
          throw new Error(`Report failed: HTTP ${response.status}`);
        }

        return response.json();
      })
      .then(setReport)
      .catch((err) => {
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
  }, [datasetId, base]);

  async function downloadReport(format) {
    setDownloading(format);
    setError("");

    try {
      const response = await fetch(`${base}/${format}`);

      if (!response.ok) {
        throw new Error(`Download failed: HTTP ${response.status}`);
      }

      const blob = await response.blob();
      const url = URL.createObjectURL(blob);

      const link = document.createElement("a");

      link.href = url;
      link.download =
        format === "pdf"
          ? "business_report.pdf"
          : "business_report.xlsx";

      document.body.appendChild(link);
      link.click();
      link.remove();

      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (err) {
      setError(err.message);
    } finally {
      setDownloading("");
    }
  }

  return (
    <section className="panel br-panel" id="reports">

      <div className="br-header">
        <div>
          <div className="br-eyebrow">
            INTELLIGENT REPORTING
          </div>

          <h2>Business Intelligence Reports</h2>

          <p>
            Transform your dataset into professional,
            actionable analytical reports.
          </p>
        </div>

        <div className="br-actions">

          <button
            className="br-button br-pdf"
            disabled={!report || !!downloading}
            onClick={() => downloadReport("pdf")}
          >
            {downloading === "pdf"
              ? "Generating..."
              : "↓ Export PDF"}
          </button>

          <button
            className="br-button br-excel"
            disabled={!report || !!downloading}
            onClick={() => downloadReport("excel")}
          >
            {downloading === "excel"
              ? "Generating..."
              : "↓ Export Excel"}
          </button>

        </div>
      </div>

      {loading && (
        <div className="br-loading">
          Generating analytical report...
        </div>
      )}

      {error && (
        <div className="br-error" role="alert">
          {error}
        </div>
      )}

      {report && (
        <>
          <div className="br-dataset">
            <small>SELECTED DATASET</small>
            <h3>{report.filename}</h3>
          </div>

          <div className="br-kpis">

            {[
              ["Total Rows", report.rows],
              ["Total Columns", report.columns],
              ["Missing Cells", report.missing_cells],
              ["Duplicate Rows", report.duplicate_rows],
              ["Completeness", `${report.completeness}%`]
            ].map(([label, value]) => (
              <article className="br-kpi" key={label}>
                <small>{label}</small>
                <strong>{value}</strong>
              </article>
            ))}

          </div>

          <div className="br-block">

            <h3>Data Completeness</h3>

            <div className="br-progress">
              <div
                className="br-progress-fill"
                style={{
                  width: `${Math.max(
                    0,
                    Math.min(100, report.completeness)
                  )}%`
                }}
              />
            </div>

            <p>{report.completeness}% of cells are populated.</p>

          </div>

          <div className="br-block">

            <h3>Data Quality Analysis</h3>

            <div className="br-table-wrap">
              <table className="br-table">
                <thead>
                  <tr>
                    <th>Column</th>
                    <th>Data Type</th>
                    <th>Missing</th>
                    <th>Unique</th>
                  </tr>
                </thead>

                <tbody>
                  {report.quality.map((item, index) => (
                    <tr key={index}>
                      <td>{item.column}</td>
                      <td>{item.type}</td>
                      <td>{item.missing}</td>
                      <td>{item.unique}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

          </div>

          <div className="br-block">

            <h3>Statistical Analysis</h3>

            {report.statistics.length === 0 ? (
              <p>No numeric columns available.</p>
            ) : (
              <div className="br-table-wrap">
                <table className="br-table">

                  <thead>
                    <tr>
                      <th>Column</th>
                      <th>Mean</th>
                      <th>Median</th>
                      <th>Minimum</th>
                      <th>Maximum</th>
                    </tr>
                  </thead>

                  <tbody>
                    {report.statistics.map((item, index) => (
                      <tr key={index}>
                        <td>{item.column}</td>
                        <td>{item.mean}</td>
                        <td>{item.median}</td>
                        <td>{item.minimum}</td>
                        <td>{item.maximum}</td>
                      </tr>
                    ))}
                  </tbody>

                </table>
              </div>
            )}

          </div>

          <div className="br-block">

            <h3>Automated Insights</h3>

            <div className="br-insights">

              {report.insights.map((item, index) => (
                <article
                  className="br-insight"
                  key={index}
                >
                  <h4>{item.title}</h4>
                  <p>{item.message}</p>
                </article>
              ))}

            </div>

          </div>

          <div className="br-block">

            <h3>Business Recommendations</h3>

            {report.recommendations.length ? (
              report.recommendations.map((item, index) => (
                <div className="br-recommendation" key={index}>
                  <span>✦</span>
                  <p>{item}</p>
                </div>
              ))
            ) : (
              <p>No data quality recommendations generated.</p>
            )}

          </div>
        </>
      )}

    </section>
  );
}