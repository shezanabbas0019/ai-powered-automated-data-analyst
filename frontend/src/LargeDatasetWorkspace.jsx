import React, {
  useState,
  useEffect,
  useRef,
  useMemo,
  useCallback
} from "react";

import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip
} from "recharts";

import { useAuth } from "./AuthContext.jsx";

import {
  largeApi,
  largePost,
  uploadLargeDataset
} from "./largeDatasetApi.js";

import "./largeDatasetWorkspace.css";


function formatNumber(value) {

  if (value == null) return "—";

  return typeof value === "number"
    ? value.toLocaleString(undefined, {
        maximumFractionDigits: 4
      })
    : String(value);

}


function formatSize(bytes) {

  if (bytes == null) return "—";

  if (bytes >= 1024 ** 3) {

    return (
      (bytes / 1024 ** 3).toFixed(2) +
      " GB"
    );

  }

  return (
    (bytes / 1024 ** 2).toFixed(2) +
    " MB"
  );

}


function DataTable({ rows, columns }) {

  if (!rows?.length) {

    return <p>No records to display.</p>;

  }

  const headers =
    columns?.length
      ? columns
      : Object.keys(rows[0]);

  return (

    <div className="ld-table-wrap">

      <table>

        <thead>

          <tr>

            {headers.map(column => (

              <th key={column}>
                {column}
              </th>

            ))}

          </tr>

        </thead>

        <tbody>

          {rows.map((row, index) => (

            <tr key={index}>

              {headers.map(column => (

                <td key={column}>
  {row[column] == null
    ? "—"
    : typeof row[column] === "object"
      ? JSON.stringify(row[column])
      : String(row[column])}
</td>

              ))}

            </tr>

          ))}

        </tbody>

      </table>

    </div>

  );

}


export default function LargeDatasetWorkspace({
  initialDataset = null,
  embedded = false,
  onDatasetChange,
  onHistoryChange
}) {

  const { token, logout } = useAuth();

  const fileInput = useRef(null);
  const operationLock = useRef(false);

  const [config, setConfig] = useState(null);

  const [file, setFile] = useState(null);

  const [history, setHistory] = useState([]);

  const [selected, setSelected] = useState(null);

  const [profile, setProfile] = useState(null);

  const [preview, setPreview] = useState(null);

  const [page, setPage] = useState(1);

  const [progress, setProgress] = useState(0);

  const [uploading, setUploading] = useState(false);

  const [busy, setBusy] = useState(false);

  const [error, setError] = useState("");

  const [message, setMessage] = useState("");

  const [statColumn, setStatColumn] = useState("");

  const [statistics, setStatistics] = useState(null);

  const [groupColumn, setGroupColumn] = useState("");

  const [valueColumn, setValueColumn] = useState("");

  const [aggregation, setAggregation] = useState("count");

  const [chart, setChart] = useState([]);

  const [filterColumn, setFilterColumn] = useState("");

  const [filterOperator, setFilterOperator] = useState("eq");

  const [filterValue, setFilterValue] = useState("");

  const [filteredRows, setFilteredRows] = useState(null);

  const [numericStrategy, setNumericStrategy] =
    useState("median");

  const [categoricalStrategy, setCategoricalStrategy] =
    useState("unknown");

  const [removeDuplicates, setRemoveDuplicates] =
    useState(false);


  const datasetId = selected?.id;

  const columns = profile?.column_names || [];

  const numericColumns = profile?.numeric_columns || [];

  const disabled = busy || uploading;


  // =====================================
  // LOAD CONFIGURATION AND HISTORY
  // =====================================

  async function refreshHistory() {

    const result = await largeApi("/datasets");

    setHistory(
      Array.isArray(result) ? result : []
    );

  }


  useEffect(() => {

    const controller = new AbortController();

    async function initialize() {

      try {

        const settings = await largeApi(
          "/config",
          { signal: controller.signal }
        );

        const datasets = await largeApi(
          "/datasets",
          { signal: controller.signal }
        );

        if (!controller.signal.aborted) {

          setConfig(settings);

          setHistory(
            Array.isArray(datasets)
              ? datasets
              : []
          );

        }

      } catch (err) {

        if (!controller.signal.aborted) {
          setError(err.message);
        }

      }

    }

    initialize();

    return () => controller.abort();

  }, []);


  // =====================================
  // OPERATION HANDLER
  // =====================================

  async function runOperation(callback) {

    if (operationLock.current) return;

    operationLock.current = true;

    setBusy(true);
    setError("");
    setMessage("");

    try {

      await callback();

    } catch (err) {

      setError(err.message);

    } finally {

      operationLock.current = false;

      setBusy(false);

    }

  }


  // =====================================
  // OPEN DATASET
  // =====================================

  async function loadDataset(item) {

    const id = encodeURIComponent(item.id);

    const details = await largeApi(
      `/${id}/profile`
    );

    const records = await largeApi(
      `/${id}/preview?page=1&page_size=20`
    );

    setSelected(item);
    setProfile(details);
    setPreview(records);
    setPage(1);

    setStatistics(null);
    setChart([]);
    setFilteredRows(null);

    setStatColumn(
      details.numeric_columns?.[0] || ""
    );

    setGroupColumn(
      details.categorical_columns?.[0] ||
      details.column_names?.[0] ||
      ""
    );

    setValueColumn(
      details.numeric_columns?.[0] || ""
    );

    setFilterColumn(
      details.column_names?.[0] || ""
    );

    setFilterValue("");

  }

useEffect(() => {
  if (!initialDataset?.id) return;

  const timer = setTimeout(() => {
    runOperation(async () => {
      await loadDataset(initialDataset);
    });
  }, 150);

  return () => clearTimeout(timer);

}, [initialDataset?.id]);(() => {
  if (!initialDataset?.id) return;

  async function initializeDataset() {
    setBusy(true);
    setError("");

    try {
      await loadDataset(initialDataset);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  initializeDataset();

}, [initialDataset?.id]);


function openDataset(item) {
  return runOperation(
    () => loadDataset(item)
  );
}


  // =====================================
  // UPLOAD LARGE DATASET
  // =====================================

  async function handleUpload(event) {

    event.preventDefault();

    if (!file || !config || operationLock.current) {
      return;
    }

    setError("");
    setMessage("");

    const extension = file.name
      .split(".")
      .pop()
      .toLowerCase();

   const supportedFormats = Array.isArray(config.supported_formats)
  ? config.supported_formats
  : ["csv", "xlsx", "parquet"];

if (!supportedFormats.includes(extension)) {

      setError("Unsupported file format.");

      return;

    }

    const maxBytes =
      config.max_upload_gb * 1024 ** 3;

    if (file.size > maxBytes) {

      setError(
        `Maximum upload size is ${config.max_upload_gb} GB`
      );

      return;

    }

    if (
      extension === "xlsx" &&
      file.size >
        config.excel_limit_mb * 1024 ** 2
    ) {

      setError(
        "Large Excel files must be converted to CSV or Parquet."
      );

      return;

    }

    operationLock.current = true;

    setUploading(true);
    setProgress(0);

    let result = null;

    try {

      result = await uploadLargeDataset(
        file,
        token,
        setProgress
      );

      setFile(null);

      if (fileInput.current) {
        fileInput.current.value = "";
      }

      setMessage(
        "Dataset uploaded and converted to Parquet."
      );

      await refreshHistory();

      await loadDataset(result);

    } catch (err) {

      if (err.status === 401) {

        logout();

      } else {

        setError(
          result
            ? "Upload saved, but opening failed: " +
              err.message
            : err.message
        );

      }

    } finally {

      operationLock.current = false;

      setUploading(false);

    }

  }


  // =====================================
  // PAGINATION
  // =====================================

  function changePage(nextPage) {

    if (
      !datasetId ||
      nextPage < 1 ||
      nextPage > (preview?.total_pages || 1)
    ) return;

    return runOperation(async () => {

      const result = await largeApi(

        `/${encodeURIComponent(datasetId)}` +
        `/preview?page=${nextPage}&page_size=20`

      );

      setPreview(result);

      setPage(nextPage);

    });

  }


  // =====================================
  // STATISTICS
  // =====================================

  function calculateStatistics() {

    if (!datasetId || !statColumn) return;

    return runOperation(async () => {

      setStatistics(null);

      const result = await largeApi(

        `/${encodeURIComponent(datasetId)}` +
        `/statistics?column=${encodeURIComponent(statColumn)}`

      );

      setStatistics(result);

    });

  }


  // =====================================
  // AGGREGATION CHART
  // =====================================

  function generateChart() {

    if (!datasetId || !groupColumn) return;

    return runOperation(async () => {

      setChart([]);

      const result = await largePost(

        `/${encodeURIComponent(datasetId)}/aggregate`,

        {
          group_column: groupColumn,

          value_column:
            aggregation === "count"
              ? null
              : valueColumn,

          aggregation,

          limit: 30
        }

      );

      const records = (result.data || [])
        .filter(item =>
          item.value != null &&
          Number.isFinite(Number(item.value))
        )
        .map(item => ({

          name: String(
            item.category ?? "(Missing)"
          ),

          value: Number(item.value)

        }));

      setChart(records);

      if (!records.length) {

        setMessage(
          "No numerical chart results returned."
        );

      }

    });

  }


  // =====================================
  // FILTER DATASET
  // =====================================

  function applyFilter() {

    if (!datasetId || !filterColumn) return;

    return runOperation(async () => {

      setFilteredRows(null);

      const result = await largePost(

        `/${encodeURIComponent(datasetId)}/filter`,

        {
          column: filterColumn,
          operator: filterOperator,
          value: filterValue,
          limit: 100
        }

      );

      setFilteredRows(result.data || []);

    });

  }


  // =====================================
  // CLEAN DATASET
  // =====================================

  function cleanDataset() {

    if (!datasetId) return;

    return runOperation(async () => {

      const result = await largePost(

        `/${encodeURIComponent(datasetId)}/clean`,

        {
          numeric_strategy: numericStrategy,

          categorical_strategy:
            categoricalStrategy,

          remove_duplicates:
            removeDuplicates,

          drop_columns: []
        }

      );

      setMessage(
        "Cleaned dataset saved as a new dataset."
      );

    if (embedded && onDatasetChange) {
  onDatasetChange(result);
  await onHistoryChange?.();
} else {
  await refreshHistory();
  await loadDataset(result);
}

    });

  }


  // =====================================
  // DELETE DATASET
  // =====================================

  function deleteDataset(item) {

    if (
      !window.confirm(
        `Permanently delete ${item.filename}?`
      )
    ) return;

    return runOperation(async () => {

      const result = await largeApi(

        `/${encodeURIComponent(item.id)}`,

        { method: "DELETE" }

      );

      if (selected?.id === item.id) {

        setSelected(null);
        setProfile(null);
        setPreview(null);
        setStatistics(null);
        setChart([]);
        setFilteredRows(null);

      }

      await refreshHistory();

      setMessage(
        result.storage_cleanup_pending
          ? "Dataset removed. Storage cleanup is pending."
          : "Dataset deleted successfully."
      );

    });

  }


  // =====================================
  // USER INTERFACE
  // =====================================

  return (

    <div
      className="ld-workspace"
      id="large-datasets"
    >

      <section className="ld-hero">

        <span className="ld-eyebrow">
          HIGH PERFORMANCE DATA ENGINE
        </span>



      </section>


      {error && (

        <div className="ld-error" role="alert">

          {error}

          <button
            onClick={() => setError("")}
          >
            Dismiss
          </button>

        </div>

      )}


      {message && (

        <div className="ld-success" role="status">

          {message}

        </div>

      )}


      {/* UPLOAD */}
      {!embedded && (

      <section className="ld-panel">

        <h2>Upload Large Dataset</h2>

        <p>
          CSV, Excel and Parquet supported.
          Excel files are limited to 50 MB.
        </p>

        <form onSubmit={handleUpload}>

          <div className="ld-upload-zone">

            <div className="ld-upload-icon">
              ↑
            </div>

            <h3>Select your dataset</h3>

            <input
              ref={fileInput}
              type="file"
              accept=".csv,.xlsx,.parquet"
              disabled={disabled}
              onChange={event =>
                setFile(
                  event.target.files?.[0] || null
                )
              }
            />

            {file && (

              <p>

                {file.name}

                {" · "}

                {formatSize(file.size)}

              </p>

            )}

            <button
              type="submit"
              className="primary-btn"
              disabled={
                disabled || !file || !config
              }
            >

              {uploading
                ? "Processing dataset..."
                : "Upload & Analyze"}

            </button>

          </div>

        </form>


        {uploading && (

          <div className="ld-progress">

            <div className="ld-progress-heading">

              <span>

                {progress === 100
                  ? "Converting to Parquet..."
                  : "Uploading dataset..."}

              </span>

              <strong>{progress}%</strong>

            </div>

            <progress
              value={progress}
              max={100}
            />

            <small>

              Upload completion and backend
              processing are separate stages.

            </small>

          </div>

        )}

      </section>
)}

      {/* DATASET HISTORY */}
      {!embedded && (

      <section className="ld-panel">

        <div className="ld-heading">

          <h2>Large Dataset History</h2>

          <button
            disabled={disabled}
            onClick={() =>
              runOperation(refreshHistory)
            }
          >
            Refresh
          </button>

        </div>

        {!history.length ? (

          <p>No large datasets uploaded yet.</p>

        ) : (

          <div className="ld-table-wrap">

            <table>

              <thead>

                <tr>

                  <th>Dataset</th>

                  <th>Rows</th>

                  <th>Columns</th>

                  <th>Storage</th>

                  <th>Actions</th>

                </tr>

              </thead>

              <tbody>

                {history.map(item => (

                  <tr key={item.id}>

                    <td>{item.filename}</td>

                    <td>
                      {formatNumber(item.rows)}
                    </td>

                    <td>{item.columns}</td>

                    <td>
                      {formatSize(item.size_bytes)}
                    </td>

                    <td>

                      <div className="ld-actions">

                        <button
                          disabled={disabled}
                          onClick={() =>
                            openDataset(item)
                          }
                        >
                          Open
                        </button>

                        <button
                          className="danger-btn"
                          disabled={disabled}
                          onClick={() =>
                            deleteDataset(item)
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
      {busy && (

        <div className="ld-loading" role="status">

          Processing your request...

        </div>

      )}


      {selected && profile && (

        <>

          {/* DATASET OVERVIEW */}

          <section className="ld-panel">

            <h2>{selected.filename}</h2>

            <p>Dataset Overview</p>

            <div className="ld-kpis">

              {[

                ["Total Rows", profile.rows],

                ["Columns", profile.columns],

                ["Missing Cells", profile.missing_values],

                [
                  "Completeness",
                  `${formatNumber(profile.completeness)}%`
                ],

                [
                  "Storage Size",
                  formatSize(selected.size_bytes)
                ],

                [
                  "Numeric Columns",
                  numericColumns.length
                ]

              ].map(([label, value]) => (

                <article
                  className="ld-kpi"
                  key={label}
                >

                  <small>{label}</small>

                  <strong>

                    {formatNumber(value)}

                  </strong>

                </article>

              ))}

            </div>

          </section>


          {/* PREVIEW */}

          <section className="ld-panel">

            <h2>Dataset Preview</h2>

            <DataTable
              rows={
                preview?.preview ||
                preview?.data ||
                []
              }
              columns={preview?.columns}
            />

            <div className="ld-pagination">

              <button
                disabled={disabled || page <= 1}
                onClick={() =>
                  changePage(page - 1)
                }
              >
                Previous
              </button>

              <span>

                Page {formatNumber(page)}

                {" of "}

                {formatNumber(
                  preview?.total_pages || 1
                )}

              </span>

              <button
                disabled={
                  disabled ||
                  page >= (preview?.total_pages || 1)
                }
                onClick={() =>
                  changePage(page + 1)
                }
              >
                Next
              </button>

            </div>

          </section>


          {/* DATA QUALITY */}

          <section className="ld-panel">

            <h2>Column Data Quality</h2>

            <DataTable
              rows={profile.column_quality || []}
            />

          </section>


          {/* NUMERICAL STATISTICS */}

          <section className="ld-panel">

            <h2>Numerical Statistics</h2>

            <div className="ld-controls">

              <label>

                Select numerical column

                <select
                  value={statColumn}
                  disabled={disabled}
                  onChange={event => {

                    setStatColumn(event.target.value);

                    setStatistics(null);

                  }}
                >

                  <option value="">
                    Select column
                  </option>

                  {numericColumns.map(column => (

                    <option
                      key={column}
                      value={column}
                    >
                      {column}
                    </option>

                  ))}

                </select>

              </label>

              <button
                className="primary-btn"
                disabled={disabled || !statColumn}
                onClick={calculateStatistics}
              >
                Calculate Statistics
              </button>

            </div>


            {statistics && (

              <div className="ld-kpis">

                {Object.entries(statistics)
                  .filter(([key, value]) =>
                    key !== "column" &&
                    (
                      value == null ||
                      typeof value !== "object"
                    )
                  )
                  .map(([key, value]) => (

                    <article
                      className="ld-kpi"
                      key={key}
                    >

                      <small>
                        {key.replaceAll("_", " ")}
                      </small>

                      <strong>
                        {formatNumber(value)}
                      </strong>

                    </article>

                  ))}

              </div>

            )}

          </section>


          {/* AGGREGATION CHART */}

          <section className="ld-panel">

            <h2>Interactive Aggregation Chart</h2>

            <div className="ld-controls">

              <label>

                Group column

                <select
                  value={groupColumn}
                  disabled={disabled}
                  onChange={event =>
                    setGroupColumn(event.target.value)
                  }
                >

                  {columns.map(column => (

                    <option key={column}>
                      {column}
                    </option>

                  ))}

                </select>

              </label>


              <label>

                Aggregation

                <select
                  value={aggregation}
                  disabled={disabled}
                  onChange={event =>
                    setAggregation(event.target.value)
                  }
                >

                  <option value="count">
                    Count
                  </option>

                  <option value="sum">
                    Sum
                  </option>

                  <option value="avg">
                    Average
                  </option>

                  <option value="min">
                    Minimum
                  </option>

                  <option value="max">
                    Maximum
                  </option>

                </select>

              </label>


              {aggregation !== "count" && (

                <label>

                  Value column

                  <select
                    value={valueColumn}
                    disabled={disabled}
                    onChange={event =>
                      setValueColumn(event.target.value)
                    }
                  >

                    {numericColumns.map(column => (

                      <option key={column}>
                        {column}
                      </option>

                    ))}

                  </select>

                </label>

              )}


              <button
                className="primary-btn"
                disabled={
                  disabled ||
                  !groupColumn ||
                  (
                    aggregation !== "count" &&
                    !valueColumn
                  )
                }
                onClick={generateChart}
              >
                Generate Chart
              </button>

            </div>


            {chart.length > 0 && (

              <div className="ld-chart">

                <ResponsiveContainer
                  width="100%"
                  height={350}
                >

                  <BarChart data={chart}>

                    <CartesianGrid
                      strokeDasharray="3 3"
                    />

                    <XAxis
                      dataKey="name"
                      tick={{ fontSize: 11 }}
                    />

                    <YAxis />

                    <Tooltip />

                    <Bar
                      dataKey="value"
                      fill="var(--primary)"
                      radius={[6, 6, 0, 0]}
                    />

                  </BarChart>

                </ResponsiveContainer>

              </div>

            )}

          </section>


          {/* FILTER */}

          <section className="ld-panel">

            <h2>Dataset Filtering</h2>

            <div className="ld-controls">

              <label>

                Column

                <select
                  value={filterColumn}
                  disabled={disabled}
                  onChange={event =>
                    setFilterColumn(event.target.value)
                  }
                >

                  {columns.map(column => (

                    <option key={column}>
                      {column}
                    </option>

                  ))}

                </select>

              </label>


              <label>

                Operator

                <select
                  value={filterOperator}
                  disabled={disabled}
                  onChange={event =>
                    setFilterOperator(event.target.value)
                  }
                >

                  <option value="eq">
                    Equals
                  </option>

                  <option value="ne">
                    Not equal
                  </option>

                  <option value="gt">
                    Greater than
                  </option>

                  <option value="gte">
                    Greater than or equal
                  </option>

                  <option value="lt">
                    Less than
                  </option>

                  <option value="lte">
                    Less than or equal
                  </option>

                </select>

              </label>


              <label>

                Value

                <input
                  value={filterValue}
                  disabled={disabled}
                  placeholder="Enter filter value"
                  onChange={event =>
                    setFilterValue(event.target.value)
                  }
                />

              </label>


              <button
                className="primary-btn"
                disabled={disabled || !filterColumn}
                onClick={applyFilter}
              >
                Apply Filter
              </button>

            </div>


            {filteredRows !== null && (

              <>

                <p>
                  Returned records: {filteredRows.length}
                  {" (maximum 100)"}
                </p>

                <DataTable rows={filteredRows} />

              </>

            )}

          </section>


          {/* AUTOMATED CLEANING */}

          <section className="ld-panel">

            <h2>Automated Data Cleaning</h2>

            <p>

              Clean missing values and duplicates.
              Your original dataset will be preserved.

            </p>

            <div className="ld-controls">

              <label>

                Numerical strategy

                <select
                  value={numericStrategy}
                  disabled={disabled}
                  onChange={event =>
                    setNumericStrategy(event.target.value)
                  }
                >

                  <option value="median">
                    Fill with median
                  </option>

                  <option value="mean">
                    Fill with mean
                  </option>

                  <option value="zero">
                    Fill with zero
                  </option>

                  <option value="drop">
                    Drop missing rows
                  </option>

                  <option value="none">
                    No filling
                  </option>

                </select>

              </label>


              <label>

                Categorical strategy

                <select
                  value={categoricalStrategy}
                  disabled={disabled}
                  onChange={event =>
                    setCategoricalStrategy(event.target.value)
                  }
                >

                  <option value="unknown">
                    Fill with Unknown
                  </option>

                  <option value="mode">
                    Fill with mode
                  </option>

                  <option value="drop">
                    Drop missing rows
                  </option>

                  <option value="none">
                    No filling
                  </option>

                </select>

              </label>

            </div>


            <label className="ld-checkbox">

              <input
                type="checkbox"
                checked={removeDuplicates}
                disabled={disabled}
                onChange={event =>
                  setRemoveDuplicates(event.target.checked)
                }
              />

              Remove duplicate rows

            </label>


            <button
              className="primary-btn"
              disabled={disabled}
              onClick={cleanDataset}
            >
              Clean & Save Dataset
            </button>

          </section>

        </>

      )}

    </div>

  );

}