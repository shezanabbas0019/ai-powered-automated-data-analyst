# AI-Powered Automated Data Analyst

An AI-powered, full-stack data analytics platform that helps users upload datasets, explore data, perform analysis, generate visualizations, and obtain AI-assisted insights through a web-based workspace.

## Live Application

- **Frontend:** https://ai-powered-automated-data-analyst-eosin.vercel.app/
- **Backend API:** https://ai-powered-automated-data-analyst.onrender.com
- **GitHub:** https://github.com/shezanabbas0019/ai-powered-automated-data-analyst

## Features

- **Dataset Management:** Upload and manage CSV and Excel datasets.
- **Data Profiling:** Explore dataset structure, columns, data types, and statistics.
- **Data Cleaning:** Perform supported data-cleaning operations.
- **Exploratory Data Analysis:** Analyze distributions, relationships, and trends.
- **Interactive Visualizations:** Create bar, line, area, scatter, pie, and histogram charts.
- **AI-Powered Analysis:** Ask questions about datasets and generate AI-assisted executive summaries using Google Gemini.
- **Machine Learning:** Explore predictive analytics and anomaly detection.
- **SQL Analytics:** Query datasets using the SQL analytics engine.
- **Large Dataset Processing:** Use DuckDB and Polars-based processing capabilities.
- **PDF Reports:** Generate downloadable analytical reports.
- **Authentication:** User registration, login, and protected dataset access.

## Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | React, Vite, JavaScript, CSS |
| Backend | Python, FastAPI, Uvicorn |
| Data Analysis | Pandas, NumPy |
| Large Data Processing | DuckDB, Polars, PyArrow |
| Machine Learning | Scikit-learn |
| AI Integration | Google Gemini API |
| SQL Processing | SQLGlot |
| Database | SQLite |
| Authentication | JWT, pwdlib |
| Reporting | ReportLab |
| Deployment | Vercel, Render |
| Version Control | Git, GitHub |

## Project Structure

```text
ai-powered-automated-data-analyst/
├── backend/
│   ├── main.py
│   ├── auth_engine.py
│   ├── large_dataset_router.py
│   ├── large_file_engine.py
│   ├── storage_engine.py
│   ├── query_engine.py
│   ├── polars_engine.py
│   ├── phase6_engine.py
│   ├── sql_engine.py
│   └── requirements.txt
│
├── frontend/
│   ├── src/
│   ├── public/
│   └── package.json
│
├── .gitignore
└── README.md
```

## Run Locally

### 1. Clone the repository

```bash
git clone https://github.com/shezanabbas0019/ai-powered-automated-data-analyst.git
cd ai-powered-automated-data-analyst
```

### 2. Set up the backend

```bash
cd backend
python -m venv .venv
```

Activate the virtual environment on Windows:

```powershell
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r requirements.txt
```

### 3. Configure environment variables

Create a `.env` file inside the `backend` directory:

```env
JWT_SECRET=your_secure_random_secret
GEMINI_API_KEY=your_gemini_api_key
```

Use your own credentials. Do not commit `.env` files