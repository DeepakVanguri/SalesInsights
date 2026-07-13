"""
database.py — Database Access Layer for SalesInsight Pipeline

This module handles all interactions with the SQLite database:
  - Connection management
  - Query execution
  - KPI metric calculations
  - Chart data aggregations
  - Star Schema table browsing
  - Filter options retrieval

The Star Schema consists of:
  Fact Table:      fact_sales
  Dimension Tables: dim_customers, dim_products, dim_time
  Denormalized View: sales_view (used for fast dashboard queries)
"""

import sqlite3
import os

# ── Configuration ──────────────────────────────────────────────
DB_PATH = 'salesinsight.db'


# ══════════════════════════════════════════════════════════════
# CONNECTION & QUERY HELPERS
# ══════════════════════════════════════════════════════════════

def get_connection():
    """Create and return a new SQLite connection with Row factory enabled."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def query_db(query, args=(), one=False):
    """
    Execute a SQL query and return results.

    Args:
        query (str): SQL query string with ? placeholders
        args  (tuple): Parameters for the query (prevents SQL injection)
        one   (bool): If True, return only the first row

    Returns:
        A single Row (if one=True) or a list of Rows
    """
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(query, args)
    rv = cur.fetchall()
    conn.close()
    return (rv[0] if rv else None) if one else rv


def db_exists():
    """
    Check if the database file exists and contains processed data.

    Returns:
        bool: True if the database is ready with sales_view table
    """
    if not os.path.exists(DB_PATH):
        return False
    try:
        query_db("SELECT 1 FROM sales_view LIMIT 1", one=True)
        return True
    except Exception:
        return False


# ══════════════════════════════════════════════════════════════
# FILTER BUILDER
# ══════════════════════════════════════════════════════════════

def build_filters(category=None, region=None):
    """
    Build dynamic SQL WHERE clause from filter parameters.

    Args:
        category (str): Product category filter (None or 'All' = no filter)
        region   (str): Geographic region filter (None or 'All' = no filter)

    Returns:
        tuple: (where_clauses list, args list)
    """
    where_clauses = []
    args = []

    if category and category != 'All':
        where_clauses.append('category = ?')
        args.append(category)

    if region and region != 'All':
        where_clauses.append('region = ?')
        args.append(region)

    return where_clauses, args


def _where_sql(where_clauses):
    """Convert a list of WHERE conditions into a SQL WHERE string."""
    return ('WHERE ' + ' AND '.join(where_clauses)) if where_clauses else ''


# ══════════════════════════════════════════════════════════════
# KPI METRICS
# ══════════════════════════════════════════════════════════════

def get_metrics(category=None, region=None):
    """
    Calculate key performance indicators from the sales data.

    Metrics computed:
        - Total Revenue:    SUM of all revenue
        - Total Orders:     COUNT of distinct order_ids
        - Total Profit:     SUM of all profit
        - Avg Order Value:  AVG revenue per transaction

    Args:
        category (str): Optional category filter
        region   (str): Optional region filter

    Returns:
        dict: {totalRevenue, totalOrders, totalProfit, avgOrderValue}
    """
    if not db_exists():
        return {
            'totalRevenue': 0,
            'totalOrders': 0,
            'totalProfit': 0,
            'avgOrderValue': 0
        }

    wc, args = build_filters(category, region)
    w = _where_sql(wc)

    revenue = query_db(
        f'SELECT COALESCE(SUM(revenue), 0) as v FROM sales_view {w}',
        args, one=True
    )
    orders = query_db(
        f'SELECT COUNT(DISTINCT order_id) as v FROM sales_view {w}',
        args, one=True
    )
    profit = query_db(
        f'SELECT COALESCE(SUM(profit), 0) as v FROM sales_view {w}',
        args, one=True
    )
    avg_val = query_db(
        f'SELECT COALESCE(AVG(revenue), 0) as v FROM sales_view {w}',
        args, one=True
    )

    return {
        'totalRevenue': revenue['v'],
        'totalOrders': orders['v'],
        'totalProfit': profit['v'],
        'avgOrderValue': round(avg_val['v'], 2)
    }


# ══════════════════════════════════════════════════════════════
# CHART DATA AGGREGATIONS
# ══════════════════════════════════════════════════════════════

def get_chart_data(category=None, region=None):
    """
    Retrieve aggregated data for all dashboard charts.

    Charts generated:
        1. Monthly Revenue Trends  — line chart (revenue grouped by month)
        2. Top 5 Products          — bar chart (highest revenue products)
        3. Top 5 Customers         — bar chart (highest revenue customers)
        4. Sales by Region         — doughnut chart (revenue by geographic region)
        5. Revenue by Category     — bar chart (revenue by product category)

    Args:
        category (str): Optional category filter
        region   (str): Optional region filter

    Returns:
        dict: {monthlyTrends, topProducts, topCustomers, salesByRegion, revenueByCategory}
              Each contains {labels: [], data: []}
    """
    empty = {'labels': [], 'data': []}

    if not db_exists():
        return {
            'monthlyTrends': empty,
            'topProducts': empty,
            'topCustomers': empty,
            'salesByRegion': empty,
            'revenueByCategory': empty
        }

    wc, args = build_filters(category, region)
    w = _where_sql(wc)

    def _query_chart(sql):
        """Helper: execute a chart query and format as {labels, data}."""
        rows = query_db(sql, args)
        return {
            'labels': [r[0] for r in rows],
            'data': [r[1] for r in rows]
        }

    monthly_trends = _query_chart(
        f"SELECT order_month_name, SUM(revenue) "
        f"FROM sales_view {w} "
        f"GROUP BY order_month_name ORDER BY order_month_name"
    )

    top_products = _query_chart(
        f"SELECT product_name, SUM(revenue) "
        f"FROM sales_view {w} "
        f"GROUP BY product_name ORDER BY 2 DESC LIMIT 5"
    )

    top_customers = _query_chart(
        f"SELECT customer_name, SUM(revenue) "
        f"FROM sales_view {w} "
        f"GROUP BY customer_name ORDER BY 2 DESC LIMIT 5"
    )

    sales_by_region = _query_chart(
        f"SELECT region, SUM(revenue) "
        f"FROM sales_view {w} "
        f"GROUP BY region ORDER BY 2 DESC"
    )

    revenue_by_category = _query_chart(
        f"SELECT category, SUM(revenue) "
        f"FROM sales_view {w} "
        f"GROUP BY category ORDER BY 2 DESC"
    )

    return {
        'monthlyTrends': monthly_trends,
        'topProducts': top_products,
        'topCustomers': top_customers,
        'salesByRegion': sales_by_region,
        'revenueByCategory': revenue_by_category
    }


# ══════════════════════════════════════════════════════════════
# SAMPLE RECORD
# ══════════════════════════════════════════════════════════════

def get_sample_record():
    """
    Fetch a single processed record to demonstrate the pipeline output.

    Returns:
        dict: A single row with key columns, or empty dict if no data
    """
    if not db_exists():
        return {}

    # Dynamically check which columns are available
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute('PRAGMA table_info(sales_view)')
    available_cols = {col[1] for col in cur.fetchall()}
    conn.close()

    # Build column list from what's available
    desired_cols = ['order_id', 'customer_name', 'product_name', 'category',
                    'city', 'state', 'order_date', 'revenue', 'profit']
    select_cols = [c for c in desired_cols if c in available_cols]

    if not select_cols:
        return {}

    row = query_db(
        f'SELECT {", ".join(select_cols)} FROM sales_view LIMIT 1',
        one=True
    )
    return dict(row) if row else {}


# ══════════════════════════════════════════════════════════════
# FILTER OPTIONS
# ══════════════════════════════════════════════════════════════

def get_filters():
    """
    Retrieve distinct filter values for dashboard dropdowns.

    Returns:
        dict: {categories: [...], regions: [...]}
    """
    if not db_exists():
        return {'categories': [], 'regions': []}

    cats = query_db('SELECT DISTINCT category FROM sales_view ORDER BY category')
    regs = query_db('SELECT DISTINCT region FROM sales_view ORDER BY region')

    return {
        'categories': [r['category'] for r in cats],
        'regions': [r['region'] for r in regs]
    }


# ══════════════════════════════════════════════════════════════
# STAR SCHEMA TABLE BROWSER
# ══════════════════════════════════════════════════════════════

# Allowed tables for browsing (security: prevents arbitrary table access)
ALLOWED_TABLES = ['dim_customers', 'dim_products', 'dim_time', 'fact_sales']


def get_schema_table(table_name):
    """
    Browse a Star Schema table's structure and data.

    Only allows access to the 4 Star Schema tables:
        - dim_customers, dim_products, dim_time, fact_sales

    Args:
        table_name (str): Name of the table to browse

    Returns:
        dict: {columns: [...], rows: [[...], ...]} or error dict
    """
    if table_name not in ALLOWED_TABLES:
        return {'error': 'Invalid table'}

    if not db_exists():
        return {'columns': [], 'rows': []}

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    # Get column names from table schema
    cur.execute(f'PRAGMA table_info({table_name})')
    columns = [col[1] for col in cur.fetchall()]

    # Get first 100 rows of data
    cur.execute(f'SELECT * FROM {table_name} LIMIT 100')
    rows = [list(row) for row in cur.fetchall()]

    conn.close()
    return {'columns': columns, 'rows': rows}


# ══════════════════════════════════════════════════════════════
# DATABASE STATUS
# ══════════════════════════════════════════════════════════════

def get_status():
    """
    Get row counts for all Star Schema tables.

    Returns:
        dict: {loaded: bool, fact_sales: int, dim_customers: int,
               dim_products: int, dim_time: int}
    """
    if not db_exists():
        return {'loaded': False}

    fact = query_db('SELECT COUNT(*) as c FROM fact_sales', one=True)
    cust = query_db('SELECT COUNT(*) as c FROM dim_customers', one=True)
    prod = query_db('SELECT COUNT(*) as c FROM dim_products', one=True)
    time = query_db('SELECT COUNT(*) as c FROM dim_time', one=True)

    return {
        'loaded': True,
        'fact_sales': fact['c'],
        'dim_customers': cust['c'],
        'dim_products': prod['c'],
        'dim_time': time['c']
    }
