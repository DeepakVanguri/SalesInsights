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
from database import (
    get_metrics, get_chart_data, get_sample_record,
    get_filters, get_schema_table, get_status
)
from pipeline import run_pipeline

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
# SERVER STARTUP
# ══════════════════════════════════════════════════════════════

if __name__ == '__main__':
    app.run(debug=True, port=5000)
