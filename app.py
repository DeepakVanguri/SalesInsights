from flask import Flask, jsonify, render_template, request
import sqlite3
import os
from pipeline import run_pipeline

app = Flask(__name__)
DB_PATH = 'salesinsight.db'


def query_db(query, args=(), one=False):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute(query, args)
    rv = cur.fetchall()
    conn.close()
    return (rv[0] if rv else None) if one else rv


def db_exists():
    if not os.path.exists(DB_PATH):
        return False
    try:
        query_db("SELECT 1 FROM sales_view LIMIT 1", one=True)
        return True
    except Exception:
        return False


def _build_filters():
    wc, args = [], []
    cat = request.args.get('category')
    reg = request.args.get('region')
    if cat and cat != 'All':
        wc.append('category = ?'); args.append(cat)
    if reg and reg != 'All':
        wc.append('region = ?'); args.append(reg)
    return wc, args


@app.route('/')
def index():
    return render_template('index.html')

@app.route('/dashboard')
def dashboard():
    return render_template('dashboard.html')

@app.route('/explorer')
def explorer():
    return render_template('explorer.html')


@app.route('/api/upload', methods=['POST'])
def upload_file():
    keys = ('orders_file','customers_file','products_file')
    if not all(k in request.files for k in keys):
        return jsonify({'error':'Upload all 3 CSVs.'}),400
    o,c,p = [request.files[k] for k in keys]
    if any(f.filename=='' for f in [o,c,p]):
        return jsonify({'error':'Empty filename.'}),400
    os.makedirs('data',exist_ok=True)
    o.save('data/raw_orders.csv')
    c.save('data/raw_customers.csv')
    p.save('data/raw_products.csv')
    try:
        stats = run_pipeline()
        return jsonify({'success':True,'stats':stats})
    except Exception as e:
        return jsonify({'error':str(e)}),500


@app.route('/api/metrics')
def metrics():
    if not db_exists():
        return jsonify({'totalRevenue':0,'totalOrders':0,'totalProfit':0,'avgOrderValue':0})
    wc,args = _build_filters()
    w = ('WHERE '+' AND '.join(wc)) if wc else ''
    rv = query_db(f'SELECT COALESCE(SUM(revenue),0) as v FROM sales_view {w}',args,one=True)
    od = query_db(f'SELECT COUNT(DISTINCT order_id) as v FROM sales_view {w}',args,one=True)
    pf = query_db(f'SELECT COALESCE(SUM(profit),0) as v FROM sales_view {w}',args,one=True)
    av = query_db(f'SELECT COALESCE(AVG(revenue),0) as v FROM sales_view {w}',args,one=True)
    return jsonify({'totalRevenue':rv['v'],'totalOrders':od['v'],'totalProfit':pf['v'],'avgOrderValue':round(av['v'],2)})


@app.route('/api/charts')
def charts():
    empty = {'labels':[],'data':[]}
    if not db_exists():
        return jsonify({'monthlyTrends':empty,'topProducts':empty,'topCustomers':empty,'salesByRegion':empty,'revenueByCategory':empty})
    wc,args = _build_filters()
    w = ('WHERE '+' AND '.join(wc)) if wc else ''
    def q(sql):
        rows = query_db(sql, args)
        return {'labels':[r[0] for r in rows],'data':[r[1] for r in rows]}
    mt = q(f"SELECT order_month_name,SUM(revenue) FROM sales_view {w} GROUP BY order_month_name ORDER BY order_month_name")
    tp = q(f"SELECT product_name,SUM(revenue) FROM sales_view {w} GROUP BY product_name ORDER BY 2 DESC LIMIT 5")
    tc = q(f"SELECT customer_name,SUM(revenue) FROM sales_view {w} GROUP BY customer_name ORDER BY 2 DESC LIMIT 5")
    sr = q(f"SELECT region,SUM(revenue) FROM sales_view {w} GROUP BY region ORDER BY 2 DESC")
    rc = q(f"SELECT category,SUM(revenue) FROM sales_view {w} GROUP BY category ORDER BY 2 DESC")
    return jsonify({'monthlyTrends':mt,'topProducts':tp,'topCustomers':tc,'salesByRegion':sr,'revenueByCategory':rc})


@app.route('/api/sample')
def sample():
    if not db_exists(): return jsonify({})
    row = query_db('SELECT order_id,customer_name,product_name,category,city,order_date,revenue,profit FROM sales_view LIMIT 1',one=True)
    return jsonify(dict(row)) if row else jsonify({})


@app.route('/api/filters')
def filters():
    if not db_exists(): return jsonify({'categories':[],'regions':[]})
    cats = query_db('SELECT DISTINCT category FROM sales_view ORDER BY category')
    regs = query_db('SELECT DISTINCT region FROM sales_view ORDER BY region')
    return jsonify({'categories':[r['category'] for r in cats],'regions':[r['region'] for r in regs]})


@app.route('/api/schema/<table_name>')
def schema_table(table_name):
    allowed = ['dim_customers','dim_products','dim_time','fact_sales']
    if table_name not in allowed: return jsonify({'error':'Invalid table'}),400
    if not db_exists(): return jsonify({'columns':[],'rows':[]})
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(f'PRAGMA table_info({table_name})')
    columns = [c[1] for c in cur.fetchall()]
    cur.execute(f'SELECT * FROM {table_name} LIMIT 100')
    rows = [list(r) for r in cur.fetchall()]
    conn.close()
    return jsonify({'columns':columns,'rows':rows})


@app.route('/api/status')
def status():
    if not db_exists(): return jsonify({'loaded':False})
    f = query_db('SELECT COUNT(*) as c FROM fact_sales',one=True)
    c = query_db('SELECT COUNT(*) as c FROM dim_customers',one=True)
    p = query_db('SELECT COUNT(*) as c FROM dim_products',one=True)
    t = query_db('SELECT COUNT(*) as c FROM dim_time',one=True)
    return jsonify({'loaded':True,'fact_sales':f['c'],'dim_customers':c['c'],'dim_products':p['c'],'dim_time':t['c']})


if __name__ == '__main__':
    app.run(debug=True, port=5000)
