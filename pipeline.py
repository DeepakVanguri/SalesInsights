import pandas as pd
import sqlite3
import os


def run_pipeline():
    """
    SalesInsight ETL Pipeline
    Implements all 9 transformation stages as per requirements:
    1. Extraction   2. Data Cleaning   3. Normalization
    4. Data Joining  5. Data Enrichment  6. Derived Columns
    7. Time Transforms  8. Filtering  9. Star Schema + Load
    """
    print("=" * 60)
    print("  SalesInsight Data Pipeline — Starting Execution")
    print("=" * 60)

    # ── Validate raw data files ────────────────────────────────
    orders_file = 'data/raw_orders.csv'
    customers_file = 'data/raw_customers.csv'
    products_file = 'data/raw_products.csv'

    for f in [orders_file, customers_file, products_file]:
        if not os.path.exists(f):
            raise FileNotFoundError(f"{f} not found")

    # ══════════════════════════════════════════════════════════
    # STAGE 1: EXTRACTION (Data Ingestion from CSV Sources)
    # ══════════════════════════════════════════════════════════
    print("\n[1/9] EXTRACTION — Ingesting raw CSV data...")
    raw_files = {
        'file1': pd.read_csv(orders_file),
        'file2': pd.read_csv(customers_file),
        'file3': pd.read_csv(products_file),
    }

    # Auto-detect which file is which based on column signatures
    orders, customers, products = None, None, None
    for key, df in raw_files.items():
        cols = set(c.lower().strip() for c in df.columns)
        if 'quantity' in cols or 'order_date' in cols:
            orders = df
        elif 'segment' in cols or ('name' in cols and 'city' in cols):
            customers = df
        elif 'selling_price' in cols or 'product_name' in cols:
            products = df

    # Fallback: if auto-detection missed any, assign remaining
    unassigned = [df for key, df in raw_files.items()
                  if df is not orders and df is not customers and df is not products]
    for df in unassigned:
        if orders is None:
            orders = df
        elif customers is None:
            customers = df
        elif products is None:
            products = df

    if orders is None or customers is None or products is None:
        raise ValueError("Could not identify the three CSV files. Ensure they contain the expected columns: "
                         "Orders (order_id, quantity, order_date), "
                         "Customers (customer_id, name, city, segment), "
                         "Products (product_id, product_name, selling_price).")

    print(f"      Auto-detected files → Orders: {len(orders)} rows | Customers: {len(customers)} rows | Products: {len(products)} rows")

    # ══════════════════════════════════════════════════════════
    # STAGE 2: DATA CLEANING
    # ══════════════════════════════════════════════════════════
    print("\n[2/9] DATA CLEANING — Removing duplicates, handling nulls, fixing types...")

    # 2a. Remove duplicate rows
    dup_orders = orders.duplicated().sum()
    orders.drop_duplicates(inplace=True)
    dup_customers = customers.duplicated().sum()
    customers.drop_duplicates(inplace=True)
    dup_products = products.duplicated().sum()
    products.drop_duplicates(inplace=True)
    print(f"      Removed duplicates: {dup_orders} orders, {dup_customers} customers, {dup_products} products")

    # 2b. Remove rows with null customer_id
    null_cust = orders['customer_id'].isna().sum()
    orders = orders.dropna(subset=['customer_id'])
    print(f"      Removed {null_cust} rows with null customer_id")

    # 2c. Handle missing values with sensible defaults
    missing_qty = orders['quantity'].isna().sum()
    orders['quantity'] = orders['quantity'].fillna(1).astype(int)
    print(f"      Imputed {missing_qty} missing quantity values (default=1)")

    for col in ['price', 'discount', 'total_amount']:
        if col in orders.columns:
            m = orders[col].isna().sum()
            orders[col] = pd.to_numeric(orders[col], errors='coerce').fillna(0)
            if m > 0:
                print(f"      Imputed {m} missing '{col}' values (default=0)")

    # 2d. Fix data types
    orders['order_date'] = pd.to_datetime(orders['order_date'], errors='coerce')
    invalid_dates = orders['order_date'].isna().sum()
    orders = orders.dropna(subset=['order_date'])
    print(f"      Converted order_date → datetime (dropped {invalid_dates} invalid dates)")

    for col in ['cost_price', 'selling_price']:
        if col in products.columns:
            products[col] = pd.to_numeric(products[col], errors='coerce').fillna(0)

    # ══════════════════════════════════════════════════════════
    # STAGE 3: DATA NORMALIZATION / STANDARDIZATION
    # ══════════════════════════════════════════════════════════
    print("\n[3/9] NORMALIZATION — Standardizing names, formatting currency...")

    # 3a. Standardize city/state names to Title Case
    for col in ['city', 'state', 'name']:
        if col in customers.columns:
            customers[col] = customers[col].astype(str).str.strip().str.title()

    # 3b. Standardize product fields
    for col in ['product_name', 'category']:
        if col in products.columns:
            products[col] = products[col].astype(str).str.strip().str.title()

    # 3c. Format currency values to 2 decimal places
    for col in ['price', 'discount', 'total_amount']:
        if col in orders.columns:
            orders[col] = orders[col].round(2)
    for col in ['cost_price', 'selling_price']:
        if col in products.columns:
            products[col] = products[col].round(2)

    print("      City/state/product names → Title Case")
    print("      Currency values → 2 decimal places")

    # ══════════════════════════════════════════════════════════
    # STAGE 4: DATA JOINING (Integration)
    # ══════════════════════════════════════════════════════════
    print("\n[4/9] DATA JOINING — Merging Orders + Customers + Products...")
    df = pd.merge(orders, customers, on='customer_id', how='left')
    df = pd.merge(df, products, on='product_id', how='left')
    print(f"      Unified dataset: {len(df)} rows × {len(df.columns)} columns")

    # Rename for clarity
    if 'name' in df.columns:
        df = df.rename(columns={'name': 'customer_name'})

    # ══════════════════════════════════════════════════════════
    # STAGE 5: DATA ENRICHMENT
    # ══════════════════════════════════════════════════════════
    print("\n[5/9] DATA ENRICHMENT — Adding region mapping, segments, categories...")

    # 5a. Region mapping (Indian states → geographic region)
    region_map = {
        'Delhi': 'North', 'Haryana': 'North', 'Punjab': 'North',
        'Uttar Pradesh': 'North', 'Uttarakhand': 'North',
        'Himachal Pradesh': 'North', 'Rajasthan': 'North',
        'Jammu And Kashmir': 'North', 'Chandigarh': 'North',
        'Telangana': 'South', 'Karnataka': 'South', 'Tamil Nadu': 'South',
        'Kerala': 'South', 'Andhra Pradesh': 'South', 'Puducherry': 'South',
        'Maharashtra': 'West', 'Gujarat': 'West', 'Goa': 'West',
        'Madhya Pradesh': 'West', 'Chhattisgarh': 'West',
        'West Bengal': 'East', 'Odisha': 'East', 'Bihar': 'East',
        'Jharkhand': 'East', 'Assam': 'East', 'Sikkim': 'East',
        'Tripura': 'East', 'Meghalaya': 'East', 'Nagaland': 'East',
        'Manipur': 'East', 'Mizoram': 'East', 'Arunachal Pradesh': 'East',
    }

    if 'state' in df.columns:
        df['region'] = df['state'].map(region_map).fillna('Other')
    else:
        df['region'] = 'Other'

    # 5b. Ensure segment and category columns exist
    if 'segment' not in df.columns:
        df['segment'] = 'Regular'
    if 'category' not in df.columns:
        df['category'] = 'General'

    # Fill any NaN values in enrichment columns
    df['customer_name'] = df['customer_name'].fillna('Unknown')
    df['city'] = df['city'].fillna('Unknown')
    df['state'] = df['state'].fillna('Unknown')
    df['product_name'] = df['product_name'].fillna('Unknown')
    df['category'] = df['category'].fillna('General')
    df['segment'] = df['segment'].fillna('Regular')

    print(f"      Mapped {df['region'].nunique()} regions: {df['region'].unique().tolist()}")
    print(f"      Segments: {df['segment'].unique().tolist()}")
    print(f"      Categories: {df['category'].unique().tolist()}")

    # ══════════════════════════════════════════════════════════
    # STAGE 6: DERIVED COLUMNS
    # ══════════════════════════════════════════════════════════
    print("\n[6/9] DERIVED COLUMNS — Computing revenue, profit, discounted price...")

    # Revenue = quantity × selling_price
    df['revenue'] = (df['quantity'] * df['selling_price']).round(2)

    # Profit = revenue − (quantity × cost_price)
    df['profit'] = (df['revenue'] - (df['quantity'] * df['cost_price'])).round(2)

    # Discounted price = selling_price − discount (per unit)
    if 'discount' in df.columns:
        df['discounted_price'] = (df['selling_price'] - df['discount']).round(2)
    else:
        df['discounted_price'] = df['selling_price']

    print(f"      Revenue range: {df['revenue'].min():,.2f} – {df['revenue'].max():,.2f}")
    print(f"      Profit range:  {df['profit'].min():,.2f} – {df['profit'].max():,.2f}")

    # ══════════════════════════════════════════════════════════
    # STAGE 7: TIME-BASED TRANSFORMATIONS
    # ══════════════════════════════════════════════════════════
    print("\n[7/9] TIME TRANSFORMS — Extracting year, month, day, week...")

    df['order_year'] = df['order_date'].dt.year
    df['order_month'] = df['order_date'].dt.month
    df['order_month_name'] = df['order_date'].dt.strftime('%Y-%m')
    df['order_day'] = df['order_date'].dt.day
    df['order_week'] = df['order_date'].dt.isocalendar().week.astype(int)
    df['order_quarter'] = df['order_date'].dt.quarter
    df['order_day_name'] = df['order_date'].dt.day_name()

    print(f"      Date range: {df['order_date'].min().date()} to {df['order_date'].max().date()}")
    print(f"      Quarters covered: {sorted(df['order_quarter'].unique().tolist())}")

    # ══════════════════════════════════════════════════════════
    # STAGE 8: FILTERING
    # ══════════════════════════════════════════════════════════
    print("\n[8/9] FILTERING — Removing invalid transactions...")

    pre_filter = len(df)

    # Remove negative/zero quantities
    df = df[df['quantity'] > 0]

    # Remove negative revenue
    df = df[df['revenue'] >= 0]

    # Remove rows where total_amount is negative (if column exists)
    if 'total_amount' in df.columns:
        df = df[df['total_amount'] >= 0]

    filtered_count = pre_filter - len(df)
    print(f"      Filtered out {filtered_count} invalid transactions")
    print(f"      Remaining valid records: {len(df)}")

    # ══════════════════════════════════════════════════════════
    # STAGE 9: DATA MODELING (Star Schema) + LOAD
    # ══════════════════════════════════════════════════════════
    print("\n[9/9] STAR SCHEMA — Building dimension & fact tables, loading to SQLite...")

    # ── Dimension: Customers ──
    dim_customers = (
        df[['customer_id', 'customer_name', 'city', 'state', 'region', 'segment']]
        .drop_duplicates(subset=['customer_id'])
        .reset_index(drop=True)
    )

    # ── Dimension: Products ──
    dim_products = (
        df[['product_id', 'product_name', 'category', 'cost_price', 'selling_price']]
        .drop_duplicates(subset=['product_id'])
        .reset_index(drop=True)
    )

    # ── Dimension: Time ──
    time_cols = ['order_date', 'order_year', 'order_month', 'order_month_name',
                 'order_day', 'order_week', 'order_quarter', 'order_day_name']
    dim_time = (
        df[time_cols]
        .drop_duplicates(subset=['order_date'])
        .sort_values('order_date')
        .reset_index(drop=True)
    )
    dim_time.insert(0, 'time_id', range(1, len(dim_time) + 1))

    # Map time_id back to the main dataframe
    time_id_map = dict(zip(dim_time['order_date'].astype(str), dim_time['time_id']))
    df['time_id'] = df['order_date'].astype(str).map(time_id_map)

    # ── Fact: Sales ──
    fact_columns = [
        'order_id', 'customer_id', 'product_id', 'time_id', 'order_date',
        'quantity', 'price', 'discount', 'total_amount',
        'revenue', 'profit', 'discounted_price'
    ]
    fact_columns = [c for c in fact_columns if c in df.columns]
    fact_sales = df[fact_columns].copy()

    print(f"      dim_customers : {len(dim_customers)} rows")
    print(f"      dim_products  : {len(dim_products)} rows")
    print(f"      dim_time      : {len(dim_time)} rows")
    print(f"      fact_sales    : {len(fact_sales)} rows")

    # ── Load to SQLite ──
    db_path = 'salesinsight.db'
    conn = sqlite3.connect(db_path)

    # Star Schema tables
    dim_customers.to_sql('dim_customers', conn, if_exists='replace', index=False)
    dim_products.to_sql('dim_products', conn, if_exists='replace', index=False)
    dim_time.to_sql('dim_time', conn, if_exists='replace', index=False)
    fact_sales.to_sql('fact_sales', conn, if_exists='replace', index=False)

    # Denormalized view for easy dashboard querying
    df.to_sql('sales_view', conn, if_exists='replace', index=False)

    # Performance indexes
    cursor = conn.cursor()
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_fact_customer ON fact_sales(customer_id)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_fact_product ON fact_sales(product_id)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_fact_time ON fact_sales(time_id)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_fact_date ON fact_sales(order_date)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_view_category ON sales_view(category)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_view_region ON sales_view(region)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_view_date ON sales_view(order_date)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_view_customer ON sales_view(customer_id)')
    conn.commit()
    conn.close()

    print(f"\n{'=' * 60}")
    print(f"  PIPELINE COMPLETE — Database saved to {db_path}")
    print(f"{'=' * 60}")

    return {
        'orders_processed': int(len(fact_sales)),
        'customers': int(len(dim_customers)),
        'products': int(len(dim_products)),
        'time_periods': int(len(dim_time)),
        'total_revenue': float(df['revenue'].sum()),
        'total_profit': float(df['profit'].sum()),
    }


if __name__ == '__main__':
    run_pipeline()
