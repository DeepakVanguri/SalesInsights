# 🚀 SalesInsight — Deployment Guide

This guide covers step-by-step instructions on where and how to deploy the **SalesInsight ETL & Dashboard** web application.

---

## 📌 Top Deployment Platforms

| Platform | Difficulty | Cost | Best For | Recommended |
|---|---|---|---|---|
| **[Render.com](https://render.com)** | 🟢 Very Easy | 🎁 Free Tier Available | Flask / Web Apps | ⭐ **#1 Choice** |
| **[Railway.app](https://railway.app)** | 🟢 Very Easy | 💳 $5 Free Trial | Fast Deployments | ⭐ **#2 Choice** |
| **[PythonAnywhere](https://www.pythonanywhere.com)** | 🟡 Easy | 🎁 Free Tier | Classic Python Hosting | Good Alternative |
| **[Koyeb](https://www.koyeb.com)** | 🟢 Easy | 🎁 Free Tier | Containers & Web Apps | Modern Alternative |
| **Docker (AWS / GCP / DigitalOcean)** | 🔴 Moderate | 💳 Paid | Enterprise & VPS | Production Scaling |

---

## Option 1: Deploy on Render (Recommended ⭐)

Render is the easiest platform to deploy Flask applications directly from GitHub.

### Step 1: Push your code to GitHub
1. Open terminal in project directory:
   ```bash
   git add .
   git commit -m "Prepare project for deployment"
   git push origin main
   ```

### Step 2: Create Web Service on Render
1. Log in to [Render Dashboard](https://dashboard.render.com).
2. Click **New +** -> **Web Service**.
3. Connect your GitHub repository (`VanguriDeepak/Amazon-Sales-Report` or your repo).
4. Configure setting details:
   - **Name**: `salesinsight-etl`
   - **Environment**: `Python`
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `gunicorn app:app`
   - **Instance Type**: `Free`
5. Click **Create Web Service**.

Render will automatically deploy your project, and your web application will be live at `https://salesinsight-etl.onrender.com`.

---

## Option 2: Deploy on Railway

Railway automatically detects Flask projects and deploys them instantly.

### Steps:
1. Log in to [Railway.app](https://railway.app).
2. Click **New Project** -> **Deploy from GitHub repo**.
3. Select your repository.
4. Railway will auto-detect `Procfile` and `requirements.txt` and trigger build.
5. In your project settings on Railway, click **Generate Domain** to get your public URL.

---

## Option 3: Deploy on PythonAnywhere

PythonAnywhere provides a free web tier built specifically for Python and Flask applications.

### Steps:
1. Sign up for a free account at [PythonAnywhere.com](https://www.pythonanywhere.com).
2. Go to the **Consoles** tab and open a **Bash console**.
3. Clone your repository:
   ```bash
   git clone https://github.com/YOUR_USERNAME/YOUR_REPO.git
   cd YOUR_REPO
   pip install --user -r requirements.txt
   ```
4. Go to the **Web** tab:
   - Click **Add a new web app**.
   - Select **Manual configuration** -> **Python 3.11**.
5. Edit the **WSGI configuration file** (provided on PythonAnywhere web tab dashboard) and set:
   ```python
   import sys
   path = '/home/yourusername/YOUR_REPO'
   if path not in sys.path:
       sys.path.append(path)

   from app import app as application
   ```
6. Click **Reload** to publish your live app.

---

## 🛠️ Project Structure for Deployment

```
d:\projects\deepak hack/
├── app.py                 # Core Flask Web Application & API Routes
├── database.py            # SQLite Database Access Layer
├── pipeline.py            # 9-Stage ETL Data Transformation Engine
├── Procfile               # Production Server Command (gunicorn app:app)
├── render.yaml            # Render Deployment Configuration
├── runtime.txt            # Specified Python Runtime Version
├── requirements.txt       # Production Dependencies (Flask, Gunicorn, Pandas, etc.)
├── sample_data/           # Initial Datasets (orders.csv, customers.csv, products.csv)
│   ├── customers.csv
│   ├── orders.csv
│   └── products.csv
├── static/                # Frontend CSS, JS, Fonts, Icons
│   ├── css/
│   │   └── style.css
│   └── js/
│       ├── main.js
│       ├── dashboard.js
│       └── explorer.js
├── templates/             # Jinja2 HTML Templates
│   ├── index.html
│   ├── dashboard.html
│   └── explorer.html
└── DEPLOYMENT.md          # Step-by-step Deployment Guide
```

---

## 🔒 Verification & Self-Initialization

The application includes automatic database initialization (`ensure_db_initialized()` in `app.py`). 
When deployed to any cloud provider:
1. The app starts Gunicorn on the assigned dynamic port (`$PORT`).
2. If `salesinsight.db` does not exist on the server, it automatically seeds the database using datasets in `sample_data/` and runs the ETL pipeline.
3. The dashboard and API endpoints function immediately without requiring manual setup steps.
