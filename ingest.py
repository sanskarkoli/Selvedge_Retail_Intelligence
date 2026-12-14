"""CSV validation and SQLite ingestion pipeline."""

import argparse
from pathlib import Path
import sqlite3
import numpy as np
import pandas as pd

_HERE = Path(__file__).resolve().parent
PROJECT_ROOT = _HERE.parent if _HERE.name == "src" else _HERE
DEFAULT_DATA_DIR = PROJECT_ROOT / "data"
DEFAULT_DB_PATH = (
    PROJECT_ROOT / "database" / "retail_intel.db"
    if (PROJECT_ROOT / "database").is_dir()
    else PROJECT_ROOT / "retail_intel.db"
)
DEFAULT_SCHEMA_PATH = (
    PROJECT_ROOT / "database" / "schema.sql"
    if (PROJECT_ROOT / "database" / "schema.sql").exists()
    else PROJECT_ROOT / "schema.sql"
)

REQUIRED_PRODUCT_COLS = {
    "sku_id", "style_name", "category", "season",
    "cost_price", "retail_price", "lead_time_days", "received_date",
}
REQUIRED_SALES_COLS = {"sku_id", "units_sold"}
REQUIRED_INVENTORY_COLS = {"sku_id", "on_hand_qty"}

EXPECTED_SCHEMA = {
    "products": {
        "sku_id", "style_name", "category", "price_tier", "season",
        "cost_price", "retail_price", "lead_time_days", "received_date",
    },
    "sales": {"sale_id", "date", "sku_id", "units_sold", "revenue"},
    "inventory": {"sku_id", "on_hand_qty", "on_order_qty"},
}


def _normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out.columns = [str(c).lstrip("\ufeff").strip() for c in out.columns]
    return out


def _clean_text(series: pd.Series, col: str, source: str) -> pd.Series:
    if series.isna().any():
        raise ValueError(f"{source}: '{col}' has missing values.")
    cleaned = series.astype(str).str.strip()
    if (cleaned == "").any() or (cleaned.str.lower() == "nan").any():
        raise ValueError(f"{source}: '{col}' has blank values.")
    return cleaned


def _clean_number(
    series: pd.Series,
    col: str,
    source: str,
    min_val: float = 0.0,
    strictly_positive: bool = False,
    as_int: bool = False,
) -> pd.Series:
    vals = pd.to_numeric(series, errors="coerce")
    if vals.isna().any():
        raise ValueError(f"{source}: '{col}' has non-numeric or missing values.")
    if strictly_positive and (vals <= min_val).any():
        raise ValueError(f"{source}: '{col}' must be > {min_val}.")
    if not strictly_positive and (vals < min_val).any():
        raise ValueError(f"{source}: '{col}' must be >= {min_val}.")
    if as_int:
        if ((vals % 1) != 0).any():
            raise ValueError(f"{source}: '{col}' must contain whole integers.")
        return vals.astype(int)
    return vals.astype(float)


def _clean_dates(series: pd.Series, col: str, source: str) -> pd.Series:
    parsed = pd.to_datetime(series, errors="coerce")
    if parsed.isna().any():
        raise ValueError(f"{source}: '{col}' has invalid dates (expected YYYY-MM-DD).")
    return parsed.dt.strftime("%Y-%m-%d")


def _infer_price_tier(retail_prices: pd.Series) -> pd.Series:
    return pd.Series(
        np.select([retail_prices < 85.0, retail_prices <= 180.0], ["Entry", "Core"], default="Premium"),
        index=retail_prices.index,
    )


def _validate_products(df: pd.DataFrame) -> pd.DataFrame:
    work = _normalize_columns(df)
    missing = REQUIRED_PRODUCT_COLS - set(work.columns)
    if missing:
        raise ValueError(f"products.csv is missing required columns: {sorted(missing)}")
    if work.empty:
        raise ValueError("products.csv is empty.")

    out = pd.DataFrame()
    out["sku_id"] = _clean_text(work["sku_id"], "sku_id", "products.csv")
    if out["sku_id"].duplicated().any():
        dupes = out.loc[out["sku_id"].duplicated(), "sku_id"].head(5).tolist()
        raise ValueError(f"products.csv has duplicate sku_id values: {dupes}")

    out["style_name"] = _clean_text(work["style_name"], "style_name", "products.csv")
    out["category"] = _clean_text(work["category"], "category", "products.csv")
    out["season"] = _clean_text(work["season"], "season", "products.csv")
    out["cost_price"] = _clean_number(work["cost_price"], "cost_price", "products.csv").round(2)
    out["retail_price"] = _clean_number(
        work["retail_price"], "retail_price", "products.csv", strictly_positive=True
    ).round(2)

    if "price_tier" in work.columns:
        raw_tier = work["price_tier"].fillna(_infer_price_tier(out["retail_price"]))
        out["price_tier"] = _clean_text(raw_tier, "price_tier", "products.csv")
    else:
        out["price_tier"] = _infer_price_tier(out["retail_price"])

    out["lead_time_days"] = _clean_number(
        work["lead_time_days"], "lead_time_days", "products.csv", as_int=True
    )
    out["received_date"] = _clean_dates(work["received_date"], "received_date", "products.csv")
    return out


def _validate_sales(df: pd.DataFrame, products_df: pd.DataFrame) -> pd.DataFrame:
    work = _normalize_columns(df)
    missing = REQUIRED_SALES_COLS - set(work.columns)
    if missing:
        raise ValueError(f"sales.csv is missing required columns: {sorted(missing)}")

    date_col = "date" if "date" in work.columns else ("sale_date" if "sale_date" in work.columns else None)
    if date_col is None:
        raise ValueError("sales.csv is missing required column: 'date'")
    if work.empty:
        return pd.DataFrame(columns=["date", "sku_id", "units_sold", "revenue"])

    out = pd.DataFrame()
    out["date"] = _clean_dates(work[date_col], date_col, "sales.csv")
    out["sku_id"] = _clean_text(work["sku_id"], "sku_id", "sales.csv")

    unknown = sorted(set(out["sku_id"]) - set(products_df["sku_id"]))
    if unknown:
        raise ValueError(f"sales.csv references unknown sku_id values: {unknown[:5]}")

    out["units_sold"] = _clean_number(work["units_sold"], "units_sold", "sales.csv", as_int=True)
    retail_map = products_df.set_index("sku_id")["retail_price"]
    fallback_rev = out["units_sold"] * out["sku_id"].map(retail_map)
    raw_rev = work["revenue"].fillna(fallback_rev) if "revenue" in work.columns else fallback_rev
    out["revenue"] = _clean_number(raw_rev, "revenue", "sales.csv").round(2)
    return out


def _validate_inventory(df: pd.DataFrame, valid_skus: set[str]) -> pd.DataFrame:
    work = _normalize_columns(df)
    missing = REQUIRED_INVENTORY_COLS - set(work.columns)
    if missing:
        raise ValueError(f"inventory.csv is missing required columns: {sorted(missing)}")
    if work.empty:
        raise ValueError("inventory.csv is empty.")

    out = pd.DataFrame()
    out["sku_id"] = _clean_text(work["sku_id"], "sku_id", "inventory.csv")
    if out["sku_id"].duplicated().any():
        dupes = out.loc[out["sku_id"].duplicated(), "sku_id"].head(5).tolist()
        raise ValueError(f"inventory.csv has duplicate sku_id values: {dupes}")

    unknown = sorted(set(out["sku_id"]) - valid_skus)
    if unknown:
        raise ValueError(f"inventory.csv references unknown sku_id values: {unknown[:5]}")

    out["on_hand_qty"] = _clean_number(work["on_hand_qty"], "on_hand_qty", "inventory.csv", as_int=True)
    if "on_order_qty" in work.columns:
        out["on_order_qty"] = _clean_number(
            work["on_order_qty"].fillna(0), "on_order_qty", "inventory.csv", as_int=True
        )
    else:
        out["on_order_qty"] = 0
    return out


def _schema_matches(conn: sqlite3.Connection) -> bool:
    for table, expected_cols in EXPECTED_SCHEMA.items():
        cols = {row[1] for row in conn.execute(f"PRAGMA table_info({table});").fetchall()}
        if cols != expected_cols:
            return False
    return True


def initialize_database(
    db_path: Path | str = DEFAULT_DB_PATH,
    schema_path: Path | str = DEFAULT_SCHEMA_PATH,
) -> Path:
    target_db = Path(db_path)
    target_schema = Path(schema_path)
    if not target_schema.exists():
        raise FileNotFoundError(f"Schema file not found: {target_schema}")

    target_db.parent.mkdir(parents=True, exist_ok=True)
    schema_sql = target_schema.read_text(encoding="utf-8")

    with sqlite3.connect(target_db) as conn:
        conn.execute("PRAGMA foreign_keys = ON;")
        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';"
            ).fetchall()
        }
        if tables and not _schema_matches(conn):
            conn.executescript("DROP TABLE IF EXISTS sales; DROP TABLE IF EXISTS inventory; DROP TABLE IF EXISTS products;")
        conn.executescript(schema_sql)

    return target_db


def ingest_dataframes(
    products_df: pd.DataFrame,
    sales_df: pd.DataFrame,
    inventory_df: pd.DataFrame,
    db_path: Path | str = DEFAULT_DB_PATH,
    schema_path: Path | str = DEFAULT_SCHEMA_PATH,
) -> dict[str, int | Path]:
    clean_products = _validate_products(products_df)
    clean_sales = _validate_sales(sales_df, clean_products)
    clean_inventory = _validate_inventory(inventory_df, set(clean_products["sku_id"]))

    target_db = initialize_database(db_path=db_path, schema_path=schema_path)

    product_rows = [
        (
            str(r.sku_id), str(r.style_name), str(r.category), str(r.price_tier),
            str(r.season), float(r.cost_price), float(r.retail_price),
            int(r.lead_time_days), str(r.received_date),
        )
        for r in clean_products.itertuples(index=False)
    ]
    sales_rows = [
        (str(r.date), str(r.sku_id), int(r.units_sold), float(r.revenue))
        for r in clean_sales.itertuples(index=False)
    ]
    inv_rows = [
        (str(r.sku_id), int(r.on_hand_qty), int(r.on_order_qty))
        for r in clean_inventory.itertuples(index=False)
    ]

    with sqlite3.connect(target_db) as conn:
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("DELETE FROM sales;")
        conn.execute("DELETE FROM inventory;")
        conn.execute("DELETE FROM products;")

        conn.executemany(
            """
            INSERT INTO products (
                sku_id, style_name, category, price_tier, season,
                cost_price, retail_price, lead_time_days, received_date
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            product_rows,
        )
        if sales_rows:
            conn.executemany(
                "INSERT INTO sales (date, sku_id, units_sold, revenue) VALUES (?, ?, ?, ?);",
                sales_rows,
            )
        conn.executemany(
            "INSERT INTO inventory (sku_id, on_hand_qty, on_order_qty) VALUES (?, ?, ?);",
            inv_rows,
        )

    return {
        "products_loaded": len(product_rows),
        "sales_loaded": len(sales_rows),
        "inventory_loaded": len(inv_rows),
        "db_path": target_db,
    }


def ingest_from_csv(
    data_dir: Path | str = DEFAULT_DATA_DIR,
    db_path: Path | str = DEFAULT_DB_PATH,
    schema_path: Path | str = DEFAULT_SCHEMA_PATH,
) -> dict[str, int | Path]:
    src = Path(data_dir)
    paths = [src / "products.csv", src / "sales.csv", src / "inventory.csv"]
    missing = [p.name for p in paths if not p.exists()]
    if missing:
        raise FileNotFoundError(f"Missing CSV(s) in {src}: {missing}. Run 'python -m src.mock_generator' first.")

    products_df = pd.read_csv(paths[0], dtype={"sku_id": str}, encoding="utf-8-sig")
    sales_df = pd.read_csv(paths[1], dtype={"sku_id": str}, encoding="utf-8-sig")
    inventory_df = pd.read_csv(paths[2], dtype={"sku_id": str}, encoding="utf-8-sig")

    return ingest_dataframes(
        products_df, sales_df, inventory_df, db_path=db_path, schema_path=schema_path
    )


def database_has_data(db_path: Path | str = DEFAULT_DB_PATH) -> bool:
    target_db = Path(db_path)
    if not target_db.exists():
        return False
    try:
        with sqlite3.connect(target_db) as conn:
            if not _schema_matches(conn):
                return False
            return int(conn.execute("SELECT COUNT(*) FROM products;").fetchone()[0]) > 0
    except sqlite3.Error:
        return False


def main() -> None:
    parser = argparse.ArgumentParser(description="Load retail CSV files into SQLite.")
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    parser.add_argument("--db-path", type=Path, default=DEFAULT_DB_PATH)
    args = parser.parse_args()

    res = ingest_from_csv(data_dir=args.data_dir, db_path=args.db_path)
    print(
        f"Loaded {res['products_loaded']} products, "
        f"{res['sales_loaded']} sales rows, "
        f"{res['inventory_loaded']} inventory rows into {res['db_path']}"
    )


if __name__ == "__main__":
    main()
