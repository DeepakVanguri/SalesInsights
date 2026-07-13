# 📊 SalesInsight — Automated ETL Data Pipeline for Business Intelligence

> Transform fragmented, messy sales CSV data into structured, query-ready analytics through a fully automated 9-stage ETL pipeline with a real-time interactive dashboard.

---

## 📋 Table of Contents

- [Problem Statement](#-problem-statement)
- [Our Solution](#-our-solution)
- [Architecture Overview](#-architecture-overview)
- [ETL Pipeline — 9 Transformation Stages](#-etl-pipeline--9-transformation-stages)
- [Star Schema Data Model](#-star-schema-data-model)
- [Tech Stack](#-tech-stack)
- [Project Structure](#-project-structure)
- [Setup & Installation](#-setup--installation)
- [Usage Guide](#-usage-guide)
- [API Endpoints](#-api-endpoints)
- [Key Features](#-key-features)
- [Sample Data](#-sample-data)
- [Team](#-team)

---

## 🔴 Problem Statement

Modern businesses generate sales data from multiple disparate sources — orders, customers, and products — each stored in separate CSV files with **inconsistent formats, missing values, duplicates, and no unified schema**. This creates critical challenges:

| Challenge | Impact |
|---|---|
| **Fragmented Data** | Orders, customers, and products live in separate files with no common structure |
| **Dirty Data** | Null values, duplicate rows, inconsistent formatting, and invalid dates pollute raw files |
| **No Unified View** | Business analysts cannot get a single, consolidated view of sales performance |
| **Manual Processing** | Teams spend hours manually cleaning, joining, and analyzing spreadsheets |
| **No Real-Time Insights** | Revenue, profit, trends, and KPIs are not available on-demand |
| **Schema Variability** | Different data sources use different column names and structures for the same information |

### The Core Question

> *How can we take raw, messy, multi-source CSV sales data and automatically transform it into clean, structured, query-ready analytics — served through a real-time dashboard?*

---

## ✅ Our Solution

**SalesInsight** is an end-to-end data engineering solution that implements a fully automated **ETL (Extract, Transform, Load) pipeline** with the following capabilities:

1. **Dual Upload Mode** — Choose between:
   - **Single CSV Mode** 📄 — Upload one consolidated `sales.csv` file with all your data. The pipeline intelligently auto-detects and maps columns regardless of naming conventions.
   - **Three CSV Mode** 📁 — Upload separate Orders, Customers, and Products files. The system auto-detects which file is which based on column signatures.

2. **9-Stage Transformation Pipeline** — Raw data passes through extraction, cleaning, normalization, joining/mapping, enrichment, derived columns, time transforms, filtering, and star schema modeling.

3. **Star Schema Data Warehouse** — Outputs a properly modeled data warehouse with dimension tables (`dim_customers`, `dim_products`, `dim_time`) and a fact table (`fact_sales`), plus a denormalized `sales_view` for fast querying.

4. **Interactive Analytics Dashboard** — Real-time KPIs, charts (monthly trends, top products, top customers, regional breakdown, category analysis), and filterable views.

5. **Data Explorer** — Browse and inspect all Star Schema tables directly in the browser.

---

## 🏗 Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                      USER INTERFACE (Browser)                   │
│  ┌──────────┐    ┌──────────────┐    ┌────────────────┐        │
│  │ Landing   │    │  Dashboard   │    │  Data Explorer  │        │
│  │  Page     │    │  (Charts +   │    │  (Star Schema   │        │
│  │ (Upload)  │    │   KPIs)      │    │   Browser)      │        │
│  └─────┬─────┘    └──────┬───────┘    └───────┬─────────┘        │
│        │                 │                    │                  │
├────────┼─────────────────┼────────────────────┼──────────────────┤
│        ▼                 ▼                    ▼                  │
│              Flask Web Server (app.py)                           │
│     ┌────────────┐  ┌─────────────┐  ┌──────────────┐          │
│     │ /api/upload│  │ /api/metrics│  │ /api/schema/  │          │
│     │            │  │ /api/charts │  │   <table>     │          │
│     └─────┬──────┘  └──────┬──────┘  └──────┬────────┘          │
│           │                │                │                   │
│           ▼                ▼                ▼                   │
│    ┌──────────┐     ┌──────────────┐                           │
│    │pipeline.py│     │ database.py  │                           │
│    │(9-Stage  │     │ (Query Layer)│                           │
│    │  ETL)    │     │              │                           │
│    └─────┬────┘     └──────┬───────┘                           │
│          │                 │                                    │
│          ▼                 ▼                                    │
│    ┌────────────────────────────┐                               │
│    │   SQLite (salesinsight.db) │                               │
│    │  ┌──────────┐ ┌─────────┐ │                               │
│    │  │dim_tables│ │fact_sales│ │                               │
│    │  └──────────┘ └─────────┘ │                               │
│    └────────────────────────────┘                               │
└─────────────────────────────────────────────────────────────────┘
```

---

## 🔄 ETL Pipeline — 9 Transformation Stages

The pipeline (`pipeline.py`) implements the following transformation stages:

### Stage 1: Extraction (Data Ingestion)
- Reads 3 raw CSV files from disk
- **Auto-detects** which file is Orders, Customers, or Products based on column signatures
- Supports multiple schema variations (e.g., `industry` vs `segment`, pricing columns in orders vs products)

### Stage 2: Data Cleaning
- **Removes duplicate rows** across all 3 datasets
- **Drops rows** with null `customer_id` (can't link orphan orders)
- **Imputes missing values**: `quantity → 1`, `price/discount → 0`
- **Fixes data types**: converts `order_date` to datetime, numeric columns to float
- Drops rows with unparseable dates

### Stage 3: Data Normalization / Standardization
- **Title Case normalization**: city, state, customer name, product name, category
- **Currency formatting**: rounds all monetary values to 2 decimal places
- Strips whitespace from all text columns

### Stage 4: Data Joining (Integration)
- **LEFT JOIN** Orders ↔ Customers on `customer_id`
- **LEFT JOIN** result ↔ Products on `product_id`
- Creates a unified denormalized dataset
- Renames `name` → `customer_name` for clarity

### Stage 5: Data Enrichment
- **Region mapping**: Maps states (US & Indian) to geographic regions (North/South/East/West/Midwest)
- **Segment inference**: Uses `industry` column as segment if `segment` doesn't exist
- **Creates missing columns**: Ensures `city`, `segment`, `category`, `selling_price`, `cost_price` all exist
- Fills all NULL enrichment values with sensible defaults

### Stage 6: Derived Columns
- **Revenue** = `quantity × selling_price`
- **Profit** = `revenue − (quantity × cost_price)`
- **Discounted Price** = `selling_price − discount`
- Creates `total_amount` and `price` columns if not present in source data

### Stage 7: Time-Based Transformations
- Extracts from `order_date`:
  - `order_year`, `order_month`, `order_month_name` (YYYY-MM)
  - `order_day`, `order_week`, `order_quarter`
  - `order_day_name` (Monday, Tuesday, etc.)

### Stage 8: Filtering (Data Quality Gate)
- Removes transactions with **negative/zero quantities**
- Removes transactions with **negative revenue**
- Removes transactions with **negative total_amount**

### Stage 9: Star Schema Modeling + Load
- Builds **3 Dimension Tables** + **1 Fact Table**
- Loads all tables to **SQLite** database
- Creates a denormalized `sales_view` for fast dashboard queries
- Creates **performance indexes** on frequently queried columns

---

## ⭐ Star Schema Data Model

```
                    ┌──────────────────┐
                    │   dim_customers  │
                    ├──────────────────┤
                    │ customer_id (PK) │
                    │ customer_name    │
                    │ city             │
                    │ state            │
                    │ region           │
                    │ segment          │
                    └────────┬─────────┘
                             │
┌──────────────────┐    ┌────┴──────────────┐    ┌──────────────────┐
│   dim_products   │    │    fact_sales     │    │    dim_time      │
├──────────────────┤    ├───────────────────┤    ├──────────────────┤
│ product_id (PK)  │◄───│ order_id          │───►│ time_id (PK)     │
│ product_name     │    │ customer_id (FK)  │    │ order_date       │
│ category         │    │ product_id  (FK)  │    │ order_year       │
│ cost_price       │    │ time_id     (FK)  │    │ order_month      │
│ selling_price    │    │ order_date        │    │ order_month_name │
└──────────────────┘    │ quantity          │    │ order_day        │
                        │ price            │    │ order_week       │
                        │ discount         │    │ order_quarter    │
                        │ total_amount     │    │ order_day_name   │
                        │ revenue          │    └──────────────────┘
                        │ profit           │
                        │ discounted_price │
                        └──────────────────┘
```

---

## 🛠 Tech Stack

| Layer | Technology | Purpose |
|---|---|---|
| **Backend** | Python 3.x, Flask 3.0 | Web server, API routing, file upload handling |
| **ETL Engine** | Pandas 2.1, NumPy 1.26 | Data ingestion, transformation, cleaning, joining |
| **Database** | SQLite | Lightweight data warehouse (star schema storage) |
| **Frontend** | HTML5, CSS3, JavaScript | Landing page, dashboard, data explorer |
| **Charts** | Chart.js | Interactive bar, line, doughnut charts |
| **Fonts** | Google Fonts (Inter) | Modern typography |
| **Server** | Waitress 2.1 | Production-ready WSGI server |

---

## 📁 Project Structure

```
salesinsight/
├── app.py                 # Flask web server & API routes
├── pipeline.py            # 9-stage ETL pipeline engine
├── database.py            # Database access layer (queries, KPIs, charts)
├── requirements.txt       # Production dependencies (Flask, Gunicorn, Pandas, etc.)
├── Procfile               # Production WSGI server startup command
├── render.yaml            # Render 1-click deployment configuration
├── runtime.txt            # Python environment runtime specification
├── DEPLOYMENT.md          # Complete deployment guide (Render, Railway, PythonAnywhere, Docker)
├── salesinsight.db        # SQLite database (generated after pipeline run)
│
├── data/                  # Uploaded raw CSV files (runtime)
│   ├── raw_orders.csv
│   ├── raw_customers.csv
│   └── raw_products.csv
│
├── sample_data/           # Pre-built sample CSVs for auto-seeding & testing
│   ├── orders.csv
│   ├── customers.csv
│   └── products.csv
│
├── templates/             # Jinja2 HTML templates
│   ├── index.html         # Landing page (project overview + upload modal)
│   ├── dashboard.html     # Analytics dashboard (KPIs + charts)
│   └── explorer.html      # Star Schema table browser
│
├── static/
│   ├── css/
│   │   └── styles.css     # Global stylesheet
│   └── js/
│       └── *.js           # Frontend JavaScript
│
└── README.md              # Documentation
```

---

## 🚀 Setup & Installation

### Prerequisites
- Python 3.8 or higher
- pip (Python package manager)

### Steps

```bash
# 1. Clone the repository
git clone https://github.com/VanguriDeepak/Amazon-Sales-Report.git
cd Amazon-Sales-Report

# 2. Create a virtual environment (recommended)
python -m venv .venv

# 3. Activate the virtual environment
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

# 4. Install dependencies
pip install -r requirements.txt

# 5. Run the application
python app.py
```

The server will start at **http://127.0.0.1:5000**

---

## 📖 Usage Guide

### 1. Upload CSV Data
- Open the app at `http://127.0.0.1:5000`
- Click **"Upload CSV Data"** button
- Choose your upload mode:

#### 📄 Option A: Single CSV (Recommended for consolidated datasets)
- Select the **"Single CSV"** tab
- Upload your single `sales.csv` file containing all sales data
- The pipeline **auto-detects columns** regardless of naming conventions
- Supported column names include: `order_id`, `customer_name`/`name`, `product_name`/`product`, `price`/`selling_price`/`amount`, `quantity`/`qty`, `order_date`/`date`, `category`, `state`, `city`, `segment`, `discount`, `profit`, `revenue`/`sales`/`total`, and many more

#### 📁 Option B: Three CSVs (For separate source files)
- Select the **"Three CSVs"** tab
- Upload your 3 CSV files:
  - **Orders CSV** — must contain: `order_id`, `customer_id`, `product_id`, `quantity`, `order_date`
  - **Customers CSV** — must contain: `customer_id`, `name`, `state`
  - **Products CSV** — must contain: `product_id`, `product_name`

- Click **"Execute Pipeline"** — the ETL pipeline processes all 9 stages automatically

### 2. View the Dashboard
- Navigate to **Dashboard** (`/dashboard`)
- View real-time KPIs: Total Revenue, Total Orders, Total Profit, Average Order Value
- Interactive charts: Monthly Trends, Top Products, Top Customers, Regional Breakdown, Category Analysis
- Filter by **Category** and **Region** using dropdown filters

### 3. Explore the Data Model
- Navigate to **Data Explorer** (`/explorer`)
- Browse all Star Schema tables: `dim_customers`, `dim_products`, `dim_time`, `fact_sales`
- View column names, data types, and sample rows

### Supported CSV Schemas

The pipeline is flexible and supports multiple CSV column structures:

**Single CSV Mode** — auto-detects these column patterns:
| Column | Recognized Names |
|---|---|
| Order ID | `order_id`, `id`, `row_id`, `transaction_id`, `invoice_no` |
| Customer | `customer_name`, `name`, `customer`, `buyer_name` |
| Product | `product_name`, `product`, `item_name`, `item` |
| Price | `price`, `selling_price`, `unit_price`, `amount`, `mrp` |
| Cost | `cost_price`, `cost`, `unit_cost`, `cogs` |
| Quantity | `quantity`, `qty`, `units`, `units_sold` |
| Date | `order_date`, `date`, `purchase_date`, `sale_date` |
| Category | `category`, `product_category`, `item_category` |
| Revenue | `revenue`, `sales`, `total_sales`, `total_amount`, `total` |

**Three CSV Mode** — either format works:

| File | Standard Schema | Alternate Schema |
|---|---|---|
| Orders | `order_id, customer_id, product_id, quantity, price, discount, total_amount, order_date` | `order_id, customer_id, product_id, quantity, selling_price, cost_price, order_date` |
| Customers | `customer_id, name, city, state, segment` | `customer_id, name, state, industry` |
| Products | `product_id, product_name, category, cost_price, selling_price` | `product_id, product_name, category` |

---

## 🔌 API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/` | Landing page |
| `GET` | `/dashboard` | Analytics dashboard |
| `GET` | `/explorer` | Data explorer |
| `POST` | `/api/upload` | Upload 3 CSVs and run ETL pipeline |
| `POST` | `/api/upload-single` | Upload 1 consolidated CSV and run ETL pipeline |
| `GET` | `/api/metrics?category=&region=` | KPI metrics (revenue, orders, profit, avg value) |
| `GET` | `/api/charts?category=&region=` | Chart data (5 chart types) |
| `GET` | `/api/sample` | Single sample processed record |
| `GET` | `/api/filters` | Distinct categories and regions for dropdowns |
| `GET` | `/api/schema/<table_name>` | Browse Star Schema table (columns + rows) |
| `GET` | `/api/status` | Row counts for all Star Schema tables |

---

## ✨ Key Features

- **🔄 Adaptive Schema Detection** — Auto-detects CSV file types and handles multiple column naming conventions
- **🧹 Comprehensive Data Cleaning** — Deduplication, null handling, type coercion, date validation
- **🌍 Geographic Enrichment** — Maps US and Indian states to geographic regions automatically
- **📊 Star Schema Modeling** — Proper dimensional modeling with fact and dimension tables
- **📈 Real-Time Dashboard** — Interactive KPIs and Chart.js visualizations with category/region filters
- **🔍 Data Explorer** — Browse and inspect all warehouse tables in the browser
- **⚡ Performance Indexes** — SQLite indexes on frequently queried columns for fast dashboard loads
- **🛡 Input Validation** — File type checks, security restrictions on table browsing, error handling

---

## 📦 Sample Data

The `sample_data/` directory contains pre-built CSV files for testing:

- **`orders.csv`** — 256 sample orders with prices, discounts, and amounts
- **`customers.csv`** — 31 customers with city, state, and segment info
- **`products.csv`** — 16 products across Electronics, Accessories, and Home categories

Use these to quickly test the pipeline without needing your own data.

---

## 👥 Team

**Project**: SalesInsight — Data Pipeline for Business Intelligence  
**Repository**: [Amazon-Sales-Report](https://github.com/VanguriDeepak/Amazon-Sales-Report)

---

## 📄 License

This project is built for educational and hackathon purposes.

---

*Built with ❤️ for data-driven decision making*
