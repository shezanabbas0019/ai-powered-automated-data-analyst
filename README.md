Data Analyst AI — Intelligent Analytics Platform
A full-stack data analytics web application for uploading datasets, exploring and cleaning data, building interactive visualizations, and using AI/ML features in one workspace.
Project status: Active development. This README documents features and setup discussed for the Phase 1–7 application. Some optional features depend on your local configuration and installed services.
Features
Dataset management: Upload CSV/Excel files, view saved datasets, open datasets, preview rows, and delete datasets.
Data cleaning & EDA: Explore dataset quality and perform supported cleaning and exploratory analysis operations.
Analytics dashboard: Review dataset summaries and analytics.
Advanced analytics: Use available summaries, relationships, and additional visualizations.
Multi-column chart builder: Choose an X-axis and up to eight numeric Y-axis columns; generate bar, line, area, scatter, pie, and histogram charts.
Chart options: Grouping and aggregation (sum, average, count, minimum, maximum), optional filters, and export of chart data to CSV.
AI insights and Ask AI: Access AI-assisted analysis features when configured.
AI & ML: Explore predictive analytics and anomaly-detection features.
Reports: Generate reports through the application's supported report functionality.
Technology stack
Layer	Technologies
Frontend	React, Vite, JavaScript, CSS, Recharts
Backend	Python, FastAPI, Uvicorn
Data processing	Pandas, NumPy
Machine learning	scikit-learn
Dataset registry	SQLite
Optional local AI	Ollama (when configured)

Project structure
The main files discussed in the project are:
automated_analyst_starter/
├── backend/
│   ├── main.py                 # FastAPI application
│   ├── advanced_analytics.py   # Advanced analytics endpoints
│   ├── phase6_engine.py        # AI/ML endpoints
│   ├── chart_builder.py        # Multi-column chart endpoints
│   └── ...                     # Other backend modules and local data
└── frontend/
├── package.json
└── src/
├── main.jsx            # React app and navigation
├── AdvancedAnalytics.jsx
├── Phase6Lab.jsx
├── MultiColumnCharts.jsx
├── multiColumnCharts.css
├── premiumDashboard.css
└── ...                 # Other components and styles
File names and optional modules may vary depending on the version of your local project. Do not overwrite working modules or your SQLite database when updating the UI.
Requirements
Python 3.10 or newer (use a version compatible with your dependencies)
Node.js and npm
Windows PowerShell, macOS Terminal, or Linux shell
Optional: Ollama for locally hosted AI features
Installation
Clone or open the project
cd "C:\Users\sheza\Documents\automated_analyst_starter"
Adjust the path if your project is stored elsewhere.
Backend setup
Open a terminal in backend:
cd backend
python -m venv .venv
..venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
If your repository contains requirements.txt, install its pinned dependencies:
python -m pip install -r requirements.txt
Otherwise, these are commonly used dependencies in this project:
python -m pip install fastapi uvicorn pandas numpy scikit-learn python-multipart openpyxl reportlab requests
Other modules may require additional packages; check import errors or your existing dependency file.
Start the API:
python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
API: http://127.0.0.1:8000
Interactive API documentation: http://127.0.0.1:8000/docs
Frontend setup
Open a second terminal:
cd "C:\Users\sheza\Documents\automated_analyst_starter\frontend"
npm install
npm run dev
Open http://localhost:5173 (or the address printed by Vite).
If your UI uses Framer Motion and Lucide icons but they are not installed:
npm install framer-motion lucide-react
How to use
Start the backend and frontend in separate terminals.
Open the web application.
Upload a CSV or Excel dataset using Upload Dataset.
Open Dataset History to select a previously saved dataset.
Explore the preview, charts, cleaning tools, and analytics dashboards.
In Multi-Column Charts, choose chart type, X-axis, numeric Y-axis column(s), aggregation, and optional filters; click Generate Multi-Column Chart.
Export chart data to CSV if needed.
Use AI Insights, AI & ML, Ask AI, and Reports when the relevant backend features are configured.
Example chart configuration
For a sales dataset with matching columns:
Setting	Example
Chart type	Bar
X-axis	Category
Y-axis	Sales, Profit
Aggregation	Sum
Maximum groups	30

Column choices are populated from the selected dataset; example names may not exist in every file.
API overview
Available routes depend on which modules are registered in your local backend/main.py.
Method	Route	Purpose
GET	/datasets	List saved datasets (where enabled)
POST	/upload	Upload a dataset (where enabled)
GET	/chart-builder/{dataset_id}/columns	Get column names and inferred types
POST	/chart-builder/{dataset_id}/generate	Generate chart-ready data
POST	/phase6/{dataset_id}/predict	Run predictive analysis

For authoritative request schemas and the full list of routes, see /docs after starting the backend.
Multi-column chart request example
{
"chart_type": "bar",
"x": "Category",
"y": ["Sales", "Profit"],
"aggregation": "sum",
"filters": [],
"top_n": 30,
"bins": 20
}
Replace the column names and {dataset_id} with values from your dataset and dataset registry.
Troubleshooting
Backend does not start
cd "C:\Users\sheza\Documents\automated_analyst_starter\backend"
python -m py_compile main.py chart_builder.py
python -c "import main; print('Backend imported successfully')"
Read the full traceback for the failing file or missing dependency.
Frontend does not start
cd "C:\Users\sheza\Documents\automated_analyst_starter\frontend"
npm install
npm run dev
API returns 422: Check the endpoint request schema in /docs, especially UUID dataset IDs and required JSON fields.
Prediction returns 400: Inspect the response body in browser DevTools → Network. Check target and feature columns, task type, and minimum row requirements.
Dataset History does not open: Verify that the sidebar click handler updates showHistory, and that the Saved Datasets section is rendered when showHistory is true. Ensure the section is not nested inside a !showHistory conditional.
Chart not generated: Select a valid dataset, choose a numeric Y-axis column, and inspect the backend response in DevTools.
Data and safety notes
Do not commit real user datasets, local database files, secrets, or API keys to a public repository.
Keep a backup of your SQLite database and uploaded files before modifying storage or dataset deletion logic.
Chart generation reads dataset values; it should not overwrite the original uploaded file.
AI-generated insights and ML predictions should be validated before use in important decisions.
Future enhancements
Save custom dashboards and chart configurations
Chart image export (PNG/SVG)
Interactive drill-down and cross-filtering
Date grouping and correlation heatmaps
AI-recommended chart types
Authentication and role-based access
Automated tests and deployment pipeline
License
No license has been specified yet. Add a LICENSE file if you plan to publish or distribute the project.

## 📸 Project Screenshots

### 1. Analytics Dashboard
![Analytics Dashboard](screenshots/dashboard.png)

### 2. Data Cleaning and EDA
![Data Cleaning](screenshots/data-cleaning.png)

### 3. AI Insights and Prediction
![AI Insights](screenshots/ai-insights.png)
