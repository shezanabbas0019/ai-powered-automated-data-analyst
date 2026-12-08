import LargeDatasetWorkspace from "./LargeDatasetWorkspace.jsx";
import {
  uploadLargeDataset
} from "./largeDatasetApi.js";
import AuthPage from "./AuthPage";

import {
  AuthProvider,
  useAuth
} from "./AuthContext";
import DatasetComparison from "./DatasetComparison";
import SQLAnalyst from "./sqlAnalyst";
import MultiColumnCharts from "./MultiColumnCharts";
import BusinessReports from "./BusinessReports";
import Phase6Lab from "./Phase6Lab";

// import MultiColumnCharts from "./MultiColumnCharts";


import "./phase6.css";
import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";

import {
  ResponsiveContainer,
  BarChart,
  Bar,
  CartesianGrid,
  XAxis,
  YAxis,
  Tooltip
} from "recharts";

import Phase3Panel from "./Phase3Panel";
import Phase4Dashboard from "./Phase4Dashboard";
import AdvancedAnalytics from "./AdvancedAnalytics";
import Phase5Insights from "./Phase5Insights";

import "./style.css";
import "./premiumDashboard.css";
import "./professionalUI.css";
import "./modernTheme.css";
import "./adaptiveTheme.css";

import ThemeSwitcher from "./ThemeSwitcher";
import ToastNotification from "./ToastNotification";

const API = (
  import.meta.env.VITE_API_URL ||
  "http://127.0.0.1:8000"
).replace(/\/$/, "");

// ========================================
// API HELPERS
// ========================================

async function apiRequest(path, options = {}) {
  let response;

  try {
    response = await fetch(`${API}${path}`, options);
  } catch (err) {
    if (err.name === "AbortError") throw err;

    throw new Error(
      "Cannot connect to FastAPI at " + API
    );
  }

  if (!response.ok) {
    let detail = `HTTP ${response.status}`;

    try {
      const body = await response.json();

      if (typeof body.detail === "string") {
        detail = body.detail;
      } else if (Array.isArray(body.detail)) {
        detail = body.detail
          .map((item) => item.msg || JSON.stringify(item))
          .join("; ");
      }
    } catch {
      // Use HTTP status if response is not JSON.
    }

    throw new Error(detail);
  }

  if (response.status === 204) return null;

  return response.json();
}

// Find a registered FastAPI multipart upload route.
// This prevents guessing /upload vs /datasets/upload.
async function detectUploadRoute() {
  const schema = await apiRequest("/openapi.json");
  const candidates = [];

  for (const [path, operations] of Object.entries(
    schema.paths || {}
  )) {
    const post = operations.post;
    if (!post) continue;

    const multipart =
      post.requestBody?.content?.["multipart/form-data"];

    if (!multipart) continue;

    const properties =
      multipart.schema?.properties || {};

    const likelyUpload =
      path.toLowerCase().includes("upload") ||
      (post.operationId || "")
        .toLowerCase()
        .includes("upload") ||
      Object.prototype.hasOwnProperty.call(
        properties,
        "file"
      );

    if (likelyUpload) {
      candidates.push(path);
    }
  }

  if (candidates.includes("/upload")) {
    return "/upload";
  }

  if (candidates.includes("/datasets/upload")) {
    return "/datasets/upload";
  }

  if (candidates.length === 1) {
    return candidates[0];
  }

  if (candidates.length > 1) {
    throw new Error(
      "Multiple upload routes found: " +
      candidates.join(", ") +
      ". Check your backend API documentation."
    );
  }

  throw new Error(
    "No POST file-upload route is registered in FastAPI. " +
    "The backend/main.py upload endpoint must be restored."
  );
}

function normalizeHistory(result) {
  const items = Array.isArray(result)
    ? result
    : Array.isArray(result?.datasets)
      ? result.datasets
      : [];

  return items.filter(
    (item) =>
      item &&
      typeof item.id === "string" &&
      item.id.trim().length > 0
  );
}

function normalizeChart(result) {
  const items = Array.isArray(result)
    ? result
    : Array.isArray(result?.data)
      ? result.data
      : [];

  return items.map((item, index) => ({
    name: String(
      item?.name ??
      item?.label ??
      item?.category ??
      index + 1
    ),
    value: Number(
      item?.value ??
      item?.count ??
      item?.frequency ??
      0
    ) || 0
  }));
}

function normalizePreview(result) {
  const rows = Array.isArray(result?.preview)
    ? result.preview
    : Array.isArray(result?.data)
      ? result.data
      : [];

  const columns = Array.isArray(result?.columns)
    ? result.columns
    : rows.length && rows[0]
      ? Object.keys(rows[0])
      : [];

  return { rows, columns };
}

// ========================================
// MAIN APPLICATION
// ========================================

function App() {
 const { user, token, logout } = useAuth();
  const [activeSection, setActiveSection] = useState("overview");
  const [showHistory, setShowHistory] = useState(false);

  const [data, setData] = useState(null);
  const [history, setHistory] = useState([]);
  const [file, setFile] = useState(null);
  const [uploadProgress, setUploadProgress] = useState(0);

const [largeDataset, setLargeDataset] = useState(null);

const [uploadStatus, setUploadStatus] = useState("");

const isLargeFile = file
  ? file.size > 20 * 1024 * 1024 ||
    file.name.toLowerCase().endsWith(".parquet")
  : false;

  const [uploadRoute, setUploadRoute] = useState("");
  const [uploadRouteError, setUploadRouteError] =
    useState("");

  const [preview, setPreview] = useState([]);
  const [columns, setColumns] = useState([]);

  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [totalRows, setTotalRows] = useState(0);

  const [column, setColumn] = useState("");
  const [chart, setChart] = useState([]);

  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");

  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const datasetId = data?.id || null;

  const [uploadToast, setUploadToast] = useState(""); // this add

  // ========================================
  // DATASET HISTORY
  // ========================================

  async function refreshHistory() {
  const [standard, large] = await Promise.all([
    apiRequest("/datasets"),
    apiRequest("/large/datasets")
  ]);

  const standardDatasets = normalizeHistory(
    standard
  ).map(item => ({
    ...item,
    engine: "standard"
  }));

  const largeDatasets = normalizeHistory(
    large
  ).map(item => ({
    ...item,
    engine: "large"
  }));

  const allDatasets = [
    ...standardDatasets,
    ...largeDatasets
  ];

  allDatasets.sort((a, b) =>
    String(b.created_at || "").localeCompare(
      String(a.created_at || "")
    )
  );

  setHistory(allDatasets);
}

  useEffect(() => {
    refreshHistory().catch((err) => {
      setError(
        "Unable to load datasets: " + err.message
      );
    });

    detectUploadRoute()
      .then((route) => {
        setUploadRoute(route);
        setUploadRouteError("");
      })
      .catch((err) => {
        setUploadRoute("");
        setUploadRouteError(err.message);
      });
  }, []);

  // ========================================
  // DATASET PREVIEW
  // ========================================

  useEffect(() => {
    if (!datasetId) {
      setPreview([]);
      setColumns([]);
      setTotalPages(1);
      setTotalRows(0);
      return;
    }

    const controller = new AbortController();

    apiRequest(
      `/datasets/${encodeURIComponent(datasetId)}/preview?page=${page}&page_size=10`,
      { signal: controller.signal }
    )
      .then((result) => {
        if (controller.signal.aborted) return;

        const normalized = normalizePreview(result);

        setPreview(normalized.rows);
        setColumns(normalized.columns);

        setTotalPages(
          Math.max(
            1,
            Number(result.total_pages) || 1
          )
        );

        setTotalRows(
          Number(result.total_rows) || 0
        );
      })
      .catch((err) => {
        if (err.name !== "AbortError") {
          setError(
            "Preview failed: " + err.message
          );
        }
      });

    return () => controller.abort();
  }, [datasetId, page]);

  // ========================================
  // SELECT DATASET
  // ========================================

  function selectDataset(dataset) {
    setLargeDataset(null);
    setData(dataset);
    setPage(1);
    setColumn("");
    setChart([]);
    setQuestion("");
    setAnswer("");
    setError("");
    setMessage("");
  }
  function selectLargeDataset(dataset) {
  selectDataset(null);

  setLargeDataset({
    ...dataset,
    engine: "large"
  });

  setShowHistory(false);
  setActiveSection("overview");
}

  // ========================================
  // UPLOAD CSV / EXCEL
  // ========================================

  async function uploadFile(event) {
  event.preventDefault();

  if (!file || busy) {
    return;
  }

  setBusy(true);
  setError("");
  setMessage("");
  setUploadProgress(0);
  setUploadStatus("Checking dataset...");

  let result = null;

  try {
    const extension = file.name
      .split(".")
      .pop()
      .toLowerCase();

    const config = await apiRequest(
      "/large/config"
    );

    const supportedFormats =
      config.supported_formats ||
      ["csv", "xlsx", "parquet"];

    if (!supportedFormats.includes(extension)) {
      throw new Error(
        "Unsupported file format."
      );
    }

    if (file.size === 0) {
      throw new Error("The selected file is empty.");
    }

    const maxBytes =
      config.max_upload_gb * 1024 ** 3;

    if (file.size > maxBytes) {
      throw new Error(
        `Maximum upload size is ${config.max_upload_gb} GiB.`
      );
    }

    if (
      extension === "xlsx" &&
      file.size >
        config.excel_limit_mb * 1024 ** 2
    ) {
      throw new Error(
        "Please convert large Excel files to CSV or Parquet."
      );
    }

    const useLargeEngine =
      file.size > 20 * 1024 * 1024 ||
      extension === "parquet";

    if (useLargeEngine) {

      setUploadStatus(
        "Uploading with high-performance engine..."
      );

      result = await uploadLargeDataset(
        file,
        token,
        percentage => {
          setUploadProgress(percentage);

          if (percentage === 100) {
            setUploadStatus(
              "Processing and converting to Parquet..."
            );
          }
        }
      );

    } else {

      setUploadStatus(
        "Processing with standard analytics engine..."
      );

      const form = new FormData();

      form.append("file", file);

      result = await apiRequest("/upload", {
        method: "POST",
        body: form
      });
    }

    if (
      typeof result?.id !== "string" ||
      !result.id.trim()
    ) {
      throw new Error(
        "Server returned an invalid dataset ID."
      );
    }

    if (useLargeEngine) {
      selectLargeDataset(result);
    } else {
      selectDataset(result);
      setShowHistory(false);
      setActiveSection("overview");
    }

    setUploadProgress(100);

    setUploadToast(
      "Your dataset is ready for analysis."
    );

    setFile(null);

    const fileInput =
      document.getElementById("dataset-file");

    if (fileInput) {
      fileInput.value = "";
    }

    try {
      await refreshHistory();
    } catch (err) {
      setMessage(
        "Dataset saved, but history refresh failed: " +
        err.message
      );
    }

  } catch (err) {

    if (err.status === 401) {
      logout();
    } else {
      setError(
        "Upload failed: " + err.message
      );
    }

  } finally {
    setBusy(false);
    setUploadStatus("");
  }
}

  // ========================================
  // OPEN DATASET
  // ========================================

  async function openDataset(item) {
    if (item?.engine === "large") {
  selectLargeDataset(item);
  return;
}
    if (!item?.id) {
      setError("Invalid dataset ID.");
      return;
    }

    setBusy(true);
    setError("");

    try {
      const profile = await apiRequest(
        `/datasets/${encodeURIComponent(item.id)}/profile`
      );

      selectDataset({
        id: item.id,
        filename: item.filename,
        profile
      });
    } catch (err) {
      setError(
        `Unable to open ${item.filename}: ${err.message}`
      );
    } finally {
      setBusy(false);
    }
  }

  // ========================================
  // DELETE DATASET
  // ========================================

  async function deleteDataset(id, engine = "standard") {
    if (!id) return;

    if (!window.confirm(
      "Delete this dataset permanently?"
    )) {
      return;
    }

    setBusy(true);
    setError("");

    try {
      await apiRequest(
        engine === "large"
  ? `/large/${encodeURIComponent(id)}`
  : `/datasets/${encodeURIComponent(id)}`,



        { method: "DELETE" }
      );

      if (datasetId === id) {
        selectDataset(null);
      }
      if (largeDataset?.id === id) {
  setLargeDataset(null);
}

      await refreshHistory();
      setMessage("Dataset deleted.");
    } catch (err) {
      setError(
        "Delete failed: " + err.message
      );
    } finally {
      setBusy(false);
    }
  }

  // ========================================
  // QUICK CHART
  // ========================================

  async function generateChart() {
    if (!datasetId || !column) return;

    setBusy(true);
    setError("");

    try {
      const result = await apiRequest(
        `/datasets/${encodeURIComponent(datasetId)}/chart?column=${encodeURIComponent(column)}`
      );

      setChart(normalizeChart(result));
    } catch (err) {
      setError(
        "Chart failed: " + err.message
      );
    } finally {
      setBusy(false);
    }
  }

  // ========================================
  // AI QUESTION
  // ========================================

  async function askQuestion(event) {
    event.preventDefault();

    if (!datasetId || !question.trim()) return;

    setBusy(true);
    setError("");
    setAnswer("");

    try {
      const result = await apiRequest(
        `/datasets/${encodeURIComponent(datasetId)}/ask`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json"
          },
          body: JSON.stringify({
            question: question.trim()
          })
        }
      );

      setAnswer(
        result.answer || "No answer returned."
      );
    } catch (err) {
      setError(
        "AI request failed: " + err.message
      );
    } finally {
      setBusy(false);
    }
  }

  // ========================================
  // PDF REPORT
  // ========================================



  // ========================================
  // CLEANED DATASET CALLBACK
  // ========================================

  async function handlePhase3Cleaned(result) {
    if (!result?.id) {
      setError("Cleaning returned no dataset ID.");
      return;
    }

    try {
      const profile =
        result.profile ||
        await apiRequest(
          `/datasets/${encodeURIComponent(result.id)}/profile`
        );

      selectDataset({
        id: result.id,
        filename:
          result.filename || "cleaned_dataset",
        profile
      });

      setMessage(
        "Cleaned dataset saved and selected."
      );

      await refreshHistory();
    } catch (err) {
      setError(
        "Unable to open cleaned dataset: " +
        err.message
      );
    }
  }

  const profile = data?.profile || {};

  // ========================================
  // FRONTEND
  // ========================================

  return (
    <div className="app">
    <ToastNotification
  message={uploadToast}
  onClose={() => setUploadToast("")}
/>

      {/* SIDEBAR */}

{/* ========================================
    PREMIUM SIDEBAR NAVIGATION
======================================== */}

<aside className="sidebar">

  {/* BRAND */}
  <div className="brand">
    <h2>✦ Data Analyst AI</h2>
    <p>Intelligent Analytics Platform</p>
  </div>

  {/* NAVIGATION */}
  <nav aria-label="Main navigation">

    {/* OVERVIEW */}

<a
  href="#overview"
  className={
    activeSection === "overview" ? "active" : ""
  }
  onClick={(event) => {
    event.preventDefault();

    setShowHistory(false);
    setActiveSection("overview");

    window.scrollTo({
      top: 0,
      behavior: "smooth"
    });
  }}
>
  <span>◈</span>
  Overview
</a>


    {/* DATA MANAGEMENT */}
    <div className="sidebar-group-title">
      DATA MANAGEMENT
    </div>






<a
  href="#history"
  className={activeSection === "history" ? "active" : ""}
  onClick={(event) => {
    event.preventDefault();

    setShowHistory(true);
    setActiveSection("history");

    window.scrollTo({
      top: 0,
      behavior: "instant"
    });
  }}
>
  <span>▤</span>
  Dataset History
</a>


    <a
      href="#preview"
      className={
        activeSection === "preview" ? "active" : ""
      }
      onClick={() => setActiveSection("preview")}
    >
      <span>▦</span>
      Data Preview
    </a>

    {/* VISUALIZATION */}
    <div className="sidebar-group-title">
      VISUALIZATION
    </div>

    <a
      href="#charts"
      className={
        activeSection === "charts" ? "active" : ""
      }
      onClick={() => setActiveSection("charts")}
    >
      <span>▥</span>
      Quick Charts
    </a>

    <a
      href="#multi-column-charts"
      className={
        activeSection === "multi-column-charts"
          ? "active"
          : ""
      }
      onClick={() =>
        setActiveSection("multi-column-charts")
      }
    >
      <span>▧</span>
      Multi-Column Charts
    </a>

    {/* ANALYTICS */}
    <div className="sidebar-group-title">
      ANALYTICS
    </div>

    <a
      href="#phase3"
      className={
        activeSection === "phase3" ? "active" : ""
      }
      onClick={() => setActiveSection("phase3")}
    >
      <span>⚙</span>
      Data Cleaning & EDA
    </a>

    <a
      href="#dashboard"
      className={
        activeSection === "dashboard" ? "active" : ""
      }
      onClick={() => setActiveSection("dashboard")}
    >
      <span>▣</span>
      Analytics Dashboard
    </a>

    <a
      href="#advanced-analytics"
      className={
        activeSection === "advanced-analytics"
          ? "active"
          : ""
      }
      onClick={() =>
        setActiveSection("advanced-analytics")
      }
    >
      <span>⌁</span>
      Advanced Analytics
    </a>

    {/* AI INTELLIGENCE */}
    <div className="sidebar-group-title">
      AI INTELLIGENCE
    </div>

    <a
      href="#ai-insights"
      className={
        activeSection === "ai-insights"
          ? "active"
          : ""
      }
      onClick={() => setActiveSection("ai-insights")}
    >
      <span>✧</span>
      AI Insights
    </a>

    <a
      href="#phase6"
      className={
        activeSection === "phase6" ? "active" : ""
      }
      onClick={() => setActiveSection("phase6")}
    >
      <span>◎</span>
      AI & ML
    </a>

    <a
      href="#ai-chat"
      className={
        activeSection === "ai-chat" ? "active" : ""
      }
      onClick={() => setActiveSection("ai-chat")}
    >
      <span>◉</span>
      Ask AI
    </a>

    {/* REPORTS */}
    <a
  href="#sql-analyst"
  className={
    activeSection === "sql-analyst" ? "active" : ""
  }
  onClick={() => {
    setShowHistory(false);
    setActiveSection("sql-analyst");
  }}
>
  <span>▱</span>
  AI SQL Analyst
</a>
<a
  href="#dataset-comparison"
  className={
    activeSection === "dataset-comparison"
      ? "active"
      : ""
  }
  onClick={() => {
    setShowHistory(false);
    setActiveSection("dataset-comparison");
  }}
>
  <span>⇄</span>
  Dataset Comparison
</a>
    <div className="sidebar-group-title">
      REPORTS
    </div>

    <a
      href="#reports"
      className={
        activeSection === "reports" ? "active" : ""
      }
      onClick={() => setActiveSection("reports")}
    >
      <span>▤</span>
      Reports
    </a>

  </nav>

  {/* FOOTER */}
  <div className="sidebar-footer">
    <div className="sidebar-footer-status">
      <span className="status-dot" />
      AI Analytics Workspace
    </div>

    <p>Data Analyst AI ·</p>
  </div>

</aside>


      {/* MAIN CONTENT */}
      <main className="main-content">


<header
  className="topbar premium-topbar workspace-header"
  id="overview"
>

  <div className="workspace-intro">

    <span className="workspace-eyebrow">
      ✦ INTELLIGENT ANALYTICS WORKSPACE
    </span>

    <h1>
      Data Analytics <span>Workspace</span>
    </h1>

    <p>
      Transform your datasets into insights,
      interactive visualizations and predictions.
    </p>

  </div>

  <div className="workspace-controls">

    <div className="user-profile">

      <div className="user-avatar">
        {user.name.charAt(0).toUpperCase()}
      </div>

      <div className="user-details">
        <strong>{user.name}</strong>
        <small>Personal Workspace</small>
      </div>

      <button
        type="button"
        className="logout-btn"
        onClick={logout}
        title="Logout"
      >
        Logout
      </button>

    </div>

    <div className="workspace-tools">

      <div className="workspace-status">
        <span className="status-dot" />
        System Online
      </div>

      <ThemeSwitcher />

    </div>

  </div>

</header>

{/* BACK TO DASHBOARD BUTTON */}
{showHistory && (
  <div className="history-toolbar">
    <button
      type="button"
      className="primary-btn"
      onClick={() => {
        setShowHistory(false);
        setActiveSection("overview");

        window.scrollTo({
          top: 0,
          behavior: "smooth"
        });
      }}
    >
      ← Back to Dashboard
    </button>
  </div>
)}





<section className="premium-welcome">
  <div className="welcome-content">
    <span className="welcome-tag">
      ✦ AI-POWERED DATA INTELLIGENCE
    </span>

    <h2>
      Analyze smarter.
      <br />
      <span>Discover more.</span>
    </h2>

    <p>
      Upload datasets, explore relationships,
      generate visualizations and unlock
      predictive insights in one workspace.
    </p>

    <div className="welcome-actions">
      <a href="#upload" className="welcome-primary">
        Start Analyzing ↗
      </a>

      <a
        href="#multi-column-charts"
        className="welcome-secondary"
      >
        Explore Charts
      </a>
    </div>
  </div>

  <div className="welcome-visual" aria-hidden="true">
    <div className="welcome-orb">
      <div className="welcome-orb-core" />
    </div>
    <span className="visual-label">
      INTELLIGENCE IN MOTION
    </span>
  </div>
</section>


        {error && (
          <div className="alert error" role="alert">
            <span>{error}</span>
            <button
              type="button"
              onClick={() => setError("")}
            >
              Dismiss
            </button>
          </div>
        )}

        {message && (
          <div className="alert success">
            {message}
          </div>
        )}

        {/* UPLOAD */}
        <section className="panel" id="upload">

          <div className="section-heading">
            <h2>Upload Dataset</h2>
            <span>CSV / Excel / Parquet</span>
          </div>

          <form onSubmit={uploadFile}>
            <div className="controls">
              <input
                id="dataset-file"
                type="file"
                accept=".csv,.xlsx,.parquet"
disabled={busy}
                onChange={(event) =>
                  setFile(
                    event.target.files?.[0] || null
                  )
                }
              />

              <button
                type="submit"
                className="primary-btn"
                disabled={busy || !file}
              >
                {busy
                  ? "Uploading..."
                  : "Upload & Analyze"}
              </button>
            </div>
          </form>
{file && (
  <div className="smart-upload-info">
    <p>
      <strong>File size:</strong>{" "}
      {(file.size / 1024 ** 2).toFixed(2)} MiB
    </p>
  </div>
)}

{busy && uploadStatus && (
  <div className="smart-upload-progress">

    <p>{uploadStatus}</p>

    {isLargeFile ? (
      <>
        <progress
          value={uploadProgress}
          max={100}
        />

        <small>
          Upload: {uploadProgress}%
        </small>
      </>
    ) : (
      <progress />
    )}

  </div>
)}


{!uploadRoute && (
  <p className="muted">
    Upload endpoint unavailable
  </p>
)}

        </section>

        {/* HISTORY */}
        {showHistory && (
        <section className="panel" id="history">
          <div className="section-heading">
            <h2>Saved Datasets</h2>
            <span>
              {history.length} valid datasets
            </span>
          </div>

          {history.length === 0 ? (
            <p className="muted">
              No datasets with valid IDs found.
            </p>
          ) : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Dataset</th>
                    <th>Rows</th>
                    <th>Columns</th>
                    <th>Actions</th>
                  </tr>
                </thead>

                <tbody>
                  {history.map((item) => (
                    <tr key={`${item.engine}-${item.id}`}>
                      <td>{item.filename}</td>
                      <td>{item.rows ?? "—"}</td>
                      <td>{item.columns ?? "—"}</td>

                      <td>
                        <div className="controls">
                          <button
                            type="button"
                            disabled={busy}
                            onClick={() =>
                              openDataset(item)
                            }
                          >
                            Open
                          </button>

                          <button
                            type="button"
                            className="danger-btn"
                            disabled={busy}
                            onClick={() =>
                              deleteDataset(item.id, item.engine)
                            }
                          >
                            Delete
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
        )}

{largeDataset ? (
  <>
    <LargeDatasetWorkspace
      key={largeDataset.id}
      initialDataset={largeDataset}
      embedded={true}
      onDatasetChange={selectLargeDataset}
      onHistoryChange={refreshHistory}
    />

    <MultiColumnCharts
      datasetId={largeDataset.id}
    />

    <Phase4Dashboard
      datasetId={largeDataset.id}
    />

    <AdvancedAnalytics
      datasetId={largeDataset.id}
    />

    <Phase5Insights
      datasetId={largeDataset.id}
    />

    <Phase6Lab
      datasetId={largeDataset.id}
    />

    <SQLAnalyst
      datasetId={largeDataset.id}
    />

    <BusinessReports
      datasetId={largeDataset.id}
    />
  </>
) : !datasetId ? (
          <section className="panel">
            <h2>No Dataset Selected</h2>
            <p className="muted">
              Upload a file or open a saved dataset
              to begin analysis.
            </p>
          </section>
        ) : (
          <>
            {/* DATASET SUMMARY */}
            <section className="panel">
              <div className="section-heading">
                <h2>Selected Dataset</h2>
                <span>ID: {datasetId}</span>
              </div>

              <h3>{data.filename}</h3>

              <div className="p4-kpis">
                {[
                  ["Rows", profile.rows],
                  ["Columns", profile.columns],
                  ["Missing Cells", profile.missing_values],
                  ["Duplicate Rows", profile.duplicate_rows]
                ].map(([label, value]) => (
                  <article
                    className="p4-stat"
                    key={label}
                  >
                    <small>{label}</small>
                    <strong>
                      {value ?? "—"}
                    </strong>
                  </article>
                ))}
              </div>
            </section>

            {/* DATA PREVIEW */}
            <section className="panel" id="preview">
              <div className="section-heading">
                <h2>Dataset Preview</h2>
                <span>{totalRows} rows</span>
              </div>

              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      {columns.map((name) => (
                        <th key={name}>
                          {name}
                        </th>
                      ))}
                    </tr>
                  </thead>

                  <tbody>
                    {preview.map((row, index) => (
                      <tr key={index}>
                        {columns.map((name) => (
                          <td key={name}>
                            {row?.[name] == null
                              ? "—"
                              : String(row[name])}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="pagination">
                <button
                  type="button"
                  disabled={page <= 1}
                  onClick={() =>
                    setPage((p) => p - 1)
                  }
                >
                  Previous
                </button>

                <span>
                  Page {page} of {totalPages}
                </span>

                <button
                  type="button"
                  disabled={page >= totalPages}
                  onClick={() =>
                    setPage((p) => p + 1)
                  }
                >
                  Next
                </button>
              </div>
            </section>

            {/* QUICK CHART */}
            <section className="panel" id="charts">
              <div className="section-heading">
                <h2>Quick Chart Builder</h2>
              </div>

              <div className="controls">
                <select
                  value={column}
                  onChange={(event) => {
                    setColumn(event.target.value);
                    setChart([]);
                  }}
                >
                  <option value="">
                    Select column
                  </option>

                  {columns.map((name) => (
                    <option
                      key={name}
                      value={name}
                    >
                      {name}
                    </option>
                  ))}
                </select>

                <button
                  type="button"
                  className="primary-btn"
                  disabled={!column || busy}
                  onClick={generateChart}
                >
                  Generate Chart
                </button>
              </div>

              {chart.length > 0 && (
                <div className="chart-container">
                  <ResponsiveContainer
                    width="100%"
                    height="100%"
                  >
                    <BarChart data={chart}>
                      <CartesianGrid
                        strokeDasharray="3 3"
                      />
                      <XAxis dataKey="name" />
                      <YAxis />
                      <Tooltip />
                      <Bar
                        dataKey="value"
                        fill="#14b8a6"
                      />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </section>

            {/* PHASE 3 */}
            <div id="phase3">

{/* =====================================
    PHASE 7 — MULTI-COLUMN CHART BUILDER
===================================== */}

<MultiColumnCharts
  key={`multi-${datasetId}`}
  datasetId={datasetId}
/>

              <Phase3Panel
                key={`phase3-${datasetId}`}
                datasetId={datasetId}
                onCleaned={handlePhase3Cleaned}
              />
            </div>

            {/* PHASE 4 */}
            <div id="dashboard">
              <Phase4Dashboard
                key={`dashboard-${datasetId}`}
                datasetId={datasetId}
              />
            </div>

            {/* ADVANCED ANALYTICS */}
            <div id="advanced-analytics">
              <AdvancedAnalytics
                key={`advanced-${datasetId}`}
                datasetId={datasetId}
              />
            </div>

            {/* PHASE 5 */}
            <div id="ai-insights">
              <Phase5Insights
                key={`insights-${datasetId}`}
                datasetId={datasetId}
              />
            </div>
           <div id="phase6">
  <Phase6Lab
    key={`phase6-${datasetId}`}
    datasetId={datasetId}
  />
</div>

            {/* AI CHAT */}
            <section className="panel" id="ai-chat">
              <h2>Ask AI About Your Dataset</h2>

              <form onSubmit={askQuestion}>
                <textarea
                  value={question}
                  rows={4}
                  placeholder="Ask a question about your dataset..."
                  onChange={(event) =>
                    setQuestion(event.target.value)
                  }
                />

                <div className="controls">
                  <button
                    type="submit"
                    className="primary-btn"
                    disabled={
                      busy || !question.trim()
                    }
                  >
                    {busy
                      ? "Thinking..."
                      : "Ask AI"}
                  </button>
                </div>
              </form>

              {answer && (
                <div className="answer-box">
                  <h3>AI Response</h3>
                  <p style={{ whiteSpace: "pre-wrap" }}>
                    {answer}
                  </p>
                </div>
              )}
            </section>

            {/* REPORTS */}
          {/* BUSINESS INTELLIGENCE REPORTS */}
<DatasetComparison datasets={history} />
<BusinessReports
  key={`reports-${datasetId}`}
  datasetId={datasetId}
/>
<SQLAnalyst
  key={`sql-${datasetId}`}
  datasetId={datasetId}
/>
          </>
        )}
      </main>
    </div>
  );
}

// ========================================
// AUTHENTICATION GATE
// ========================================

function AuthGate() {

  const { user, token, logout } = useAuth();

  const [ready, setReady] = useState(null);

  useEffect(() => {

    if (!token) {

      setReady(null);
      return;

    }

    const originalFetch = window.fetch;

    const authenticatedFetch = async (input, init) => {

      const request = new Request(input, init);

      const requestOrigin =
        new URL(request.url).origin;

      // Never send authentication tokens
      // to external websites.

      if (requestOrigin !== API) {

        return originalFetch.call(
          window,
          input,
          init
        );

      }

      const headers = new Headers(
        request.headers
      );

      headers.set(
        "Authorization",
        `Bearer ${token}`
      );

      const response = await originalFetch.call(

        window,

        new Request(request, {
          headers,
          redirect: "error"
        })

      );

      // Expired or invalid session.

      if (
        response.status === 401 &&
        window.fetch === authenticatedFetch
      ) {

        logout();

      }

      return response;

    };

    window.fetch = authenticatedFetch;

    setReady(token);

    return () => {

      if (window.fetch === authenticatedFetch) {

        window.fetch = originalFetch;

      }

    };

  }, [token]);

  if (!user || !token) {

    return <AuthPage />;

  }

  if (ready !== token) {

    return null;

  }

  return <App key={user.id} />;

}


// ========================================
// APPLICATION ROOT
// ========================================

createRoot(
  document.getElementById("root")
).render(

  <React.StrictMode>

    <AuthProvider>

      <AuthGate />

    </AuthProvider>

  </React.StrictMode>

);
