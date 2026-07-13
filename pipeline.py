import pandas as pd
import sqlite3
import os
import sys

# Fix Windows console encoding for special characters in print statements
if sys.platform == 'win32':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass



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
        elif 'segment' in cols or 'industry' in cols or ('name' in cols and ('city' in cols or 'state' in cols)):
            customers = df
        elif 'product_name' in cols and 'order_date' not in cols:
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
                         "Customers (customer_id, name, state), "
                         "Products (product_id, product_name).")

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

    for col in ['price', 'discount', 'total_amount', 'selling_price', 'cost_price']:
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
    for col in ['price', 'discount', 'total_amount', 'selling_price', 'cost_price']:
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

    # 5a. Region mapping (states → geographic region)
    # Supports both Indian states and US states
    region_map = {
        # Indian states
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
        # US states
        'California': 'West', 'Washington': 'West', 'Oregon': 'West',
        'Nevada': 'West', 'Arizona': 'West', 'Colorado': 'West',
        'Utah': 'West', 'Idaho': 'West', 'Montana': 'West',
        'New York': 'East', 'New Jersey': 'East', 'Pennsylvania': 'East',
        'Connecticut': 'East', 'Massachusetts': 'East',
        'Texas': 'South', 'Florida': 'South', 'Georgia': 'South',
        'North Carolina': 'South', 'Virginia': 'South', 'Tennessee': 'South',
        'Louisiana': 'South', 'Alabama': 'South', 'Mississippi': 'South',
        'South Carolina': 'South', 'Arkansas': 'South',
        'Illinois': 'Midwest', 'Ohio': 'Midwest', 'Michigan': 'Midwest',
        'Indiana': 'Midwest', 'Wisconsin': 'Midwest', 'Minnesota': 'Midwest',
        'Iowa': 'Midwest', 'Missouri': 'Midwest', 'Kansas': 'Midwest',
    }

    if 'state' in df.columns:
        df['region'] = df['state'].map(region_map).fillna('Other')
    else:
        df['region'] = 'Other'

    # 5b. Ensure segment and category columns exist
    # If 'industry' column exists (alternate schema), use it as segment
    if 'segment' not in df.columns:
        if 'industry' in df.columns:
            df['segment'] = df['industry'].fillna('Regular')
        else:
            df['segment'] = 'Regular'
    if 'category' not in df.columns:
        df['category'] = 'General'

    # 5c. Ensure city column exists (create from state if missing)
    if 'city' not in df.columns:
        df['city'] = df['state'].fillna('Unknown') if 'state' in df.columns else 'Unknown'

    # 5d. Ensure pricing columns exist in the merged dataframe
    # If cost_price/selling_price came from orders instead of products, they'll already be in df
    if 'selling_price' not in df.columns:
        df['selling_price'] = df.get('price', pd.Series(0, index=df.index))
    if 'cost_price' not in df.columns:
        df['cost_price'] = (df['selling_price'] * 0.6).round(2)  # Estimate cost at 60% of selling price

    # Fill any NaN values in enrichment columns
    if 'customer_name' in df.columns:
        df['customer_name'] = df['customer_name'].fillna('Unknown')
    else:
        df['customer_name'] = 'Unknown'
    df['city'] = df['city'].fillna('Unknown')
    if 'state' not in df.columns:
        df['state'] = 'Unknown'
    else:
        df['state'] = df['state'].fillna('Unknown')
    if 'product_name' not in df.columns:
        df['product_name'] = 'Unknown'
    else:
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
        df['discount'] = 0
        df['discounted_price'] = df['selling_price']

    # Ensure total_amount exists (compute from quantity × selling_price if missing)
    if 'total_amount' not in df.columns:
        df['total_amount'] = df['revenue'].copy()

    # Ensure price column exists
    if 'price' not in df.columns:
        df['price'] = df['selling_price'].copy()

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


def run_single_pipeline():
    """
    SalesInsight Single-File ETL Pipeline
    Processes a single consolidated sales CSV file (e.g., sales.csv)
    that contains all order, customer, and product data in one file.

    Stages:
    1. Extraction   2. Data Cleaning   3. Normalization
    4. Column Mapping  5. Data Enrichment  6. Derived Columns
    7. Time Transforms  8. Filtering  9. Star Schema + Load
    """
    print("=" * 60)
    print("  SalesInsight Single-File Pipeline — Starting Execution")
    print("=" * 60)

    # ── Validate raw data file ────────────────────────────────
    sales_file = 'data/raw_sales.csv'
    if not os.path.exists(sales_file):
        raise FileNotFoundError(f"{sales_file} not found")

    # ══════════════════════════════════════════════════════════
    # STAGE 1: EXTRACTION
    # ══════════════════════════════════════════════════════════
    print("\n[1/9] EXTRACTION — Ingesting single CSV file...")
    df = pd.read_csv(sales_file)
    original_rows = len(df)
    original_cols = list(df.columns)
    print(f"      Loaded: {original_rows} rows x {len(original_cols)} columns")
    print(f"      Columns: {original_cols}")

    # Normalize column names: strip whitespace, lowercase, replace spaces with underscores
    df.columns = [c.strip().lower().replace(' ', '_').replace('-', '_') for c in df.columns]
    print(f"      Normalized columns: {list(df.columns)}")

    # ══════════════════════════════════════════════════════════
    # STAGE 2: DATA CLEANING
    # ══════════════════════════════════════════════════════════
    print("\n[2/9] DATA CLEANING — Removing duplicates, handling nulls, fixing types...")

    # 2a. Remove duplicate rows
    dup_count = df.duplicated().sum()
    df.drop_duplicates(inplace=True)
    print(f"      Removed {dup_count} duplicate rows")

    # 2b. Detect and parse date column
    date_col = None
    date_candidates = ['order_date', 'date', 'order_date', 'purchase_date', 'sale_date',
                       'transaction_date', 'created_at', 'created_date']
    for c in date_candidates:
        if c in df.columns:
            date_col = c
            break
    # If no standard date column found, try to detect one
    if date_col is None:
        for c in df.columns:
            if 'date' in c:
                date_col = c
                break

    if date_col is None:
        raise ValueError("No date column found. Expected one of: order_date, date, purchase_date, sale_date")

    df['order_date'] = pd.to_datetime(df[date_col], errors='coerce')
    invalid_dates = df['order_date'].isna().sum()
    df = df.dropna(subset=['order_date'])
    if date_col != 'order_date':
        print(f"      Mapped '{date_col}' -> 'order_date'")
    print(f"      Converted order_date -> datetime (dropped {invalid_dates} invalid dates)")

    # 2c. Detect quantity column
    qty_col = None
    for c in ['quantity', 'qty', 'units', 'units_sold', 'order_quantity']:
        if c in df.columns:
            qty_col = c
            break
    if qty_col and qty_col != 'quantity':
        df = df.rename(columns={qty_col: 'quantity'})
        print(f"      Mapped '{qty_col}' -> 'quantity'")
    if 'quantity' in df.columns:
        missing_qty = df['quantity'].isna().sum()
        df['quantity'] = df['quantity'].fillna(1).astype(int)
        if missing_qty > 0:
            print(f"      Imputed {missing_qty} missing quantity values (default=1)")
    else:
        df['quantity'] = 1
        print("      No quantity column found, defaulting to 1")

    # 2d. Handle numeric columns
    numeric_cols = ['price', 'selling_price', 'cost_price', 'unit_price', 'amount',
                    'total_amount', 'total', 'revenue', 'profit', 'discount',
                    'discount_amount', 'sales', 'total_sales', 'net_amount']
    for col in numeric_cols:
        if col in df.columns:
            m = df[col].isna().sum()
            df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)
            if m > 0:
                print(f"      Imputed {m} missing '{col}' values (default=0)")

    print(f"      Remaining records after cleaning: {len(df)}")

    # ══════════════════════════════════════════════════════════
    # STAGE 3: NORMALIZATION / STANDARDIZATION
    # ══════════════════════════════════════════════════════════
    print("\n[3/9] NORMALIZATION — Standardizing text fields, formatting currency...")

    # Standardize text columns to Title Case
    text_cols = ['city', 'state', 'region', 'country', 'customer_name', 'name',
                 'product_name', 'product', 'category', 'sub_category', 'segment',
                 'ship_mode', 'ship_city', 'ship_state']
    for col in text_cols:
        if col in df.columns:
            df[col] = df[col].astype(str).str.strip().str.title()
            df[col] = df[col].replace('Nan', pd.NA)

    # Round currency columns
    currency_cols = ['price', 'selling_price', 'cost_price', 'unit_price', 'amount',
                     'total_amount', 'total', 'revenue', 'profit', 'discount',
                     'sales', 'total_sales']
    for col in currency_cols:
        if col in df.columns:
            df[col] = df[col].round(2)

    print("      Text fields -> Title Case")
    print("      Currency values -> 2 decimal places")

    # ══════════════════════════════════════════════════════════
    # STAGE 4: COLUMN MAPPING (Intelligent Column Resolution)
    # ══════════════════════════════════════════════════════════
    print("\n[4/9] COLUMN MAPPING — Resolving column names to standard schema...")

    # Map order_id
    if 'order_id' not in df.columns:
        for c in ['row_id', 'id', 'transaction_id', 'invoice_no', 'invoice']:
            if c in df.columns:
                df = df.rename(columns={c: 'order_id'})
                print(f"      Mapped '{c}' -> 'order_id'")
                break
        if 'order_id' not in df.columns:
            df['order_id'] = range(1, len(df) + 1)
            print("      Generated sequential order_id")

    # Map customer identifier
    if 'customer_id' not in df.columns:
        for c in ['cust_id', 'customer_code', 'buyer_id']:
            if c in df.columns:
                df = df.rename(columns={c: 'customer_id'})
                print(f"      Mapped '{c}' -> 'customer_id'")
                break
        if 'customer_id' not in df.columns:
            # Try to derive from customer_name
            if 'customer_name' in df.columns:
                df['customer_id'] = pd.factorize(df['customer_name'])[0] + 1
                df['customer_id'] = 'C' + df['customer_id'].astype(str).str.zfill(3)
                print("      Generated customer_id from customer_name")
            elif 'name' in df.columns:
                df['customer_id'] = pd.factorize(df['name'])[0] + 1
                df['customer_id'] = 'C' + df['customer_id'].astype(str).str.zfill(3)
                df = df.rename(columns={'name': 'customer_name'})
                print("      Generated customer_id from name, renamed 'name' -> 'customer_name'")
            else:
                df['customer_id'] = 'C001'
                print("      No customer column found, defaulting to C001")

    # Map customer_name
    if 'customer_name' not in df.columns:
        for c in ['name', 'customer', 'buyer_name', 'buyer']:
            if c in df.columns:
                df = df.rename(columns={c: 'customer_name'})
                print(f"      Mapped '{c}' -> 'customer_name'")
                break
        if 'customer_name' not in df.columns:
            df['customer_name'] = df['customer_id'].astype(str)

    # Map product identifier
    if 'product_id' not in df.columns:
        for c in ['prod_id', 'product_code', 'sku', 'item_id', 'asin']:
            if c in df.columns:
                df = df.rename(columns={c: 'product_id'})
                print(f"      Mapped '{c}' -> 'product_id'")
                break
        if 'product_id' not in df.columns:
            if 'product_name' in df.columns:
                df['product_id'] = pd.factorize(df['product_name'])[0] + 1
                df['product_id'] = 'P' + df['product_id'].astype(str).str.zfill(3)
                print("      Generated product_id from product_name")
            elif 'product' in df.columns:
                df['product_id'] = pd.factorize(df['product'])[0] + 1
                df['product_id'] = 'P' + df['product_id'].astype(str).str.zfill(3)
                df = df.rename(columns={'product': 'product_name'})
                print("      Generated product_id from product")
            else:
                df['product_id'] = 'P001'
                print("      No product column found, defaulting to P001")

    # Map product_name
    if 'product_name' not in df.columns:
        for c in ['product', 'item_name', 'item', 'description']:
            if c in df.columns:
                df = df.rename(columns={c: 'product_name'})
                print(f"      Mapped '{c}' -> 'product_name'")
                break
        if 'product_name' not in df.columns:
            df['product_name'] = df['product_id'].astype(str)

    # Map selling_price
    if 'selling_price' not in df.columns:
        for c in ['price', 'unit_price', 'sales_price', 'mrp', 'amount']:
            if c in df.columns:
                df['selling_price'] = df[c]
                print(f"      Mapped '{c}' -> 'selling_price'")
                break
        if 'selling_price' not in df.columns:
            # Try to compute from total/quantity
            if 'total_amount' in df.columns and 'quantity' in df.columns:
                df['selling_price'] = (df['total_amount'] / df['quantity']).round(2)
                print("      Computed selling_price from total_amount / quantity")
            elif 'sales' in df.columns and 'quantity' in df.columns:
                df['selling_price'] = (df['sales'] / df['quantity']).round(2)
                print("      Computed selling_price from sales / quantity")
            elif 'revenue' in df.columns and 'quantity' in df.columns:
                df['selling_price'] = (df['revenue'] / df['quantity']).round(2)
                print("      Computed selling_price from revenue / quantity")
            elif 'total' in df.columns and 'quantity' in df.columns:
                df['selling_price'] = (df['total'] / df['quantity']).round(2)
                print("      Computed selling_price from total / quantity")
            else:
                df['selling_price'] = 0
                print("      WARNING: No price column found, defaulting to 0")

    # Map cost_price
    if 'cost_price' not in df.columns:
        for c in ['cost', 'unit_cost', 'cogs', 'cost_of_goods']:
            if c in df.columns:
                df['cost_price'] = df[c]
                print(f"      Mapped '{c}' -> 'cost_price'")
                break
        if 'cost_price' not in df.columns:
            # Estimate cost at 60% of selling price
            df['cost_price'] = (df['selling_price'] * 0.6).round(2)
            print("      Estimated cost_price as 60% of selling_price")

    # Map category
    if 'category' not in df.columns:
        for c in ['product_category', 'item_category', 'type', 'product_type']:
            if c in df.columns:
                df = df.rename(columns={c: 'category'})
                print(f"      Mapped '{c}' -> 'category'")
                break
        if 'category' not in df.columns:
            df['category'] = 'General'
            print("      No category column found, defaulting to 'General'")

    print(f"      Final columns: {list(df.columns)}")

    # ══════════════════════════════════════════════════════════
    # STAGE 5: DATA ENRICHMENT
    # ══════════════════════════════════════════════════════════
    print("\n[5/9] DATA ENRICHMENT — Adding region mapping, segments...")

    # Region mapping (US + Indian states)
    region_map = {
        # Indian states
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
        # US states
        'California': 'West', 'Washington': 'West', 'Oregon': 'West',
        'Nevada': 'West', 'Arizona': 'West', 'Colorado': 'West',
        'New York': 'East', 'New Jersey': 'East', 'Pennsylvania': 'East',
        'Connecticut': 'East', 'Massachusetts': 'East',
        'Texas': 'South', 'Florida': 'South', 'Georgia': 'South',
        'North Carolina': 'South', 'Virginia': 'South', 'Tennessee': 'South',
        'Illinois': 'Midwest', 'Ohio': 'Midwest', 'Michigan': 'Midwest',
        'Indiana': 'Midwest', 'Wisconsin': 'Midwest', 'Minnesota': 'Midwest',
    }

    # If no region column, try to derive from state
    if 'region' not in df.columns:
        if 'state' in df.columns:
            df['region'] = df['state'].map(region_map).fillna('Other')
            print(f"      Mapped state -> region")
        elif 'ship_state' in df.columns:
            df['region'] = df['ship_state'].map(region_map).fillna('Other')
            print(f"      Mapped ship_state -> region")
        else:
            df['region'] = 'Other'
            print("      No state column found, region defaulting to 'Other'")

    # Ensure segment exists
    if 'segment' not in df.columns:
        for c in ['industry', 'customer_segment', 'customer_type', 'type']:
            if c in df.columns:
                df['segment'] = df[c].fillna('Regular')
                print(f"      Mapped '{c}' -> 'segment'")
                break
        if 'segment' not in df.columns:
            df['segment'] = 'Regular'

    # Ensure city exists
    if 'city' not in df.columns:
        for c in ['ship_city', 'billing_city']:
            if c in df.columns:
                df['city'] = df[c]
                print(f"      Mapped '{c}' -> 'city'")
                break
        if 'city' not in df.columns:
            df['city'] = df.get('state', pd.Series('Unknown', index=df.index))

    # Ensure state exists
    if 'state' not in df.columns:
        for c in ['ship_state', 'billing_state']:
            if c in df.columns:
                df['state'] = df[c]
                break
        if 'state' not in df.columns:
            df['state'] = 'Unknown'

    # Fill NaN values in key columns
    df['customer_name'] = df['customer_name'].fillna('Unknown')
    df['city'] = df['city'].fillna('Unknown')
    df['state'] = df['state'].fillna('Unknown')
    df['product_name'] = df['product_name'].fillna('Unknown')
    df['category'] = df['category'].fillna('General')
    df['segment'] = df['segment'].fillna('Regular')
    df['region'] = df['region'].fillna('Other')

    print(f"      Regions: {df['region'].unique().tolist()}")
    print(f"      Segments: {df['segment'].unique().tolist()}")
    print(f"      Categories: {df['category'].unique().tolist()}")

    # ══════════════════════════════════════════════════════════
    # STAGE 6: DERIVED COLUMNS
    # ══════════════════════════════════════════════════════════
    print("\n[6/9] DERIVED COLUMNS — Computing revenue, profit, discounted price...")

    # Revenue
    if 'revenue' not in df.columns:
        # Try to use existing total/sales columns first
        if 'sales' in df.columns and df['sales'].sum() > 0:
            df['revenue'] = df['sales'].round(2)
            print("      Used 'sales' column as revenue")
        elif 'total_sales' in df.columns and df['total_sales'].sum() > 0:
            df['revenue'] = df['total_sales'].round(2)
            print("      Used 'total_sales' column as revenue")
        elif 'total_amount' in df.columns and df['total_amount'].sum() > 0:
            df['revenue'] = df['total_amount'].round(2)
            print("      Used 'total_amount' column as revenue")
        elif 'total' in df.columns and df['total'].sum() > 0:
            df['revenue'] = df['total'].round(2)
            print("      Used 'total' column as revenue")
        elif 'amount' in df.columns and df['amount'].sum() > 0:
            df['revenue'] = df['amount'].round(2)
            print("      Used 'amount' column as revenue")
        else:
            df['revenue'] = (df['quantity'] * df['selling_price']).round(2)
            print("      Computed revenue = quantity x selling_price")

    # Profit
    if 'profit' not in df.columns:
        df['profit'] = (df['revenue'] - (df['quantity'] * df['cost_price'])).round(2)
        print("      Computed profit = revenue - (quantity x cost_price)")

    # Discount
    if 'discount' not in df.columns:
        if 'discount_amount' in df.columns:
            df['discount'] = df['discount_amount']
        else:
            df['discount'] = 0

    # Discounted price
    df['discounted_price'] = (df['selling_price'] - df['discount']).round(2)

    # Ensure total_amount exists
    if 'total_amount' not in df.columns:
        df['total_amount'] = df['revenue'].copy()

    # Ensure price column exists
    if 'price' not in df.columns:
        df['price'] = df['selling_price'].copy()

    print(f"      Revenue range: {df['revenue'].min():,.2f} - {df['revenue'].max():,.2f}")
    print(f"      Profit range:  {df['profit'].min():,.2f} - {df['profit'].max():,.2f}")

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
    if 'quantity' in df.columns:
        df = df[df['quantity'] > 0]

    # Remove negative revenue
    df = df[df['revenue'] >= 0]

    # Remove rows where total_amount is negative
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
    cust_cols = [c for c in ['customer_id', 'customer_name', 'city', 'state', 'region', 'segment']
                 if c in df.columns]
    dim_customers = (
        df[cust_cols]
        .drop_duplicates(subset=['customer_id'])
        .reset_index(drop=True)
    )

    # ── Dimension: Products ──
    prod_cols = [c for c in ['product_id', 'product_name', 'category', 'cost_price', 'selling_price']
                 if c in df.columns]
    dim_products = (
        df[prod_cols]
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

    # Map time_id back to main df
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

    dim_customers.to_sql('dim_customers', conn, if_exists='replace', index=False)
    dim_products.to_sql('dim_products', conn, if_exists='replace', index=False)
    dim_time.to_sql('dim_time', conn, if_exists='replace', index=False)
    fact_sales.to_sql('fact_sales', conn, if_exists='replace', index=False)

    # Denormalized view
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
