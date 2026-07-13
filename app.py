"""
app.py — Flask Web Server & API Routes for SalesInsight Pipeline

This module handles:
  - Page routing (landing page, dashboard, data explorer)
  - REST API endpoints for the frontend
  - CSV file upload and pipeline execution

All database logic is in database.py
All ETL pipeline logic is in pipeline.py
"""

from flask import Flask, jsonify, render_template, request
import os
import shutil
from database import (
    get_metrics, get_chart_data, get_sample_record,
    get_filters, get_schema_table, get_status, db_exists
)
from pipeline import run_pipeline, run_single_pipeline

app = Flask(__name__)


# ══════════════════════════════════════════════════════════════
# PAGE ROUTES
# ══════════════════════════════════════════════════════════════

@app.route('/')
def index():
    """Landing page — project overview, pipeline architecture, features."""
    return render_template('index.html')


@app.route('/dashboard')
def dashboard():
    """Analytics dashboard — KPIs, charts, filters."""
    return render_template('dashboard.html')


@app.route('/explorer')
def explorer():
    """Data explorer — browse Star Schema tables."""
    return render_template('explorer.html')


# ══════════════════════════════════════════════════════════════
# FILE UPLOAD & PIPELINE EXECUTION
# ══════════════════════════════════════════════════════════════

@app.route('/api/upload', methods=['POST'])
def upload_file():
    """
    Accept 3 CSV files (Orders, Customers, Products),
    save them to disk, and execute the ETL pipeline.

    Returns:
        JSON: {success: true, stats: {...}} or {error: "..."}
    """
    required_files = ('orders_file', 'customers_file', 'products_file')

    # Validate all 3 files are present
    if not all(key in request.files for key in required_files):
        return jsonify({'error': 'Upload all 3 CSVs.'}), 400

    orders, customers, products = [request.files[k] for k in required_files]

    # Validate no empty filenames
    if any(f.filename == '' for f in [orders, customers, products]):
        return jsonify({'error': 'Empty filename.'}), 400

    # Save raw files to data/ directory
    os.makedirs('data', exist_ok=True)
    orders.save('data/raw_orders.csv')
    customers.save('data/raw_customers.csv')
    products.save('data/raw_products.csv')

    # Execute the ETL pipeline
    try:
        stats = run_pipeline()
        return jsonify({'success': True, 'stats': stats})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/upload-single', methods=['POST'])
def upload_single_file():
    """
    Accept a single consolidated sales CSV file,
    save it to disk, and execute the single-file ETL pipeline.

    Returns:
        JSON: {success: true, stats: {...}} or {error: "..."}
    """
    if 'sales_file' not in request.files:
        return jsonify({'error': 'No file uploaded.'}), 400

    sales = request.files['sales_file']

    if sales.filename == '':
        return jsonify({'error': 'Empty filename.'}), 400

    # Save raw file to data/ directory
    os.makedirs('data', exist_ok=True)
    sales.save('data/raw_sales.csv')

    # Execute the single-file ETL pipeline
    try:
        stats = run_single_pipeline()
        return jsonify({'success': True, 'stats': stats})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ══════════════════════════════════════════════════════════════
# REST API ENDPOINTS
# ══════════════════════════════════════════════════════════════

@app.route('/api/metrics')
def metrics():
    """Return KPI metrics (revenue, orders, profit, avg order value)."""
    category = request.args.get('category')
    region = request.args.get('region')
    return jsonify(get_metrics(category, region))


@app.route('/api/charts')
def charts():
    """Return aggregated chart data for all 5 dashboard charts."""
    category = request.args.get('category')
    region = request.args.get('region')
    return jsonify(get_chart_data(category, region))


@app.route('/api/sample')
def sample():
    """Return a single example processed record."""
    return jsonify(get_sample_record())


@app.route('/api/filters')
def filters():
    """Return distinct categories and regions for filter dropdowns."""
    return jsonify(get_filters())


@app.route('/api/schema/<table_name>')
def schema_table(table_name):
    """Browse a Star Schema table's columns and data."""
    result = get_schema_table(table_name)
    if 'error' in result:
        return jsonify(result), 400
    return jsonify(result)


@app.route('/api/status')
def status():
    """Return row counts for all Star Schema tables."""
    return jsonify(get_status())


# ══════════════════════════════════════════════════════════════
# AUTO-INITIALIZATION & SERVER STARTUP
# ══════════════════════════════════════════════════════════════

def ensure_db_initialized():
    """Seed the SQLite database with sample data if it doesn't exist yet."""
    if not db_exists():
        os.makedirs('data', exist_ok=True)
        sample_orders = os.path.join('sample_data', 'orders.csv')
        sample_cust = os.path.join('sample_data', 'customers.csv')
        sample_prod = os.path.join('sample_data', 'products.csv')

        if os.path.exists(sample_orders) and os.path.exists(sample_cust) and os.path.exists(sample_prod):
            shutil.copy(sample_orders, 'data/raw_orders.csv')
            shutil.copy(sample_cust, 'data/raw_customers.csv')
            shutil.copy(sample_prod, 'data/raw_products.csv')
            try:
                run_pipeline()
                print("Database auto-seeded successfully with sample data.")
            except Exception as e:
                print(f"Error seeding database on startup: {e}")

# Run initialization check on module load (ensures database is ready for Gunicorn / WSGI)
ensure_db_initialized()


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    debug = os.environ.get('FLASK_ENV') == 'development'
    app.run(host='0.0.0.0', port=port, debug=debug)
