"""Retail KPI calculations, reorder alerts, markdown simulator, and GMROI matrix."""

from datetime import date
from pathlib import Path
import sqlite3
import numpy as np
import pandas as pd

try:
    from src.ingest import DEFAULT_DB_PATH
except ModuleNotFoundError:
    from ingest import DEFAULT_DB_PATH

PRICE_TIER_ORDER = ["Entry", "Core", "Premium"]
QUADRANT_STR_BENCHMARK = 50.0
QUADRANT_GMROI_BENCHMARK = 1.25

SKU_METRIC_COLUMNS = [
    "sku_id", "style_name", "category", "price_tier", "season",
    "cost_price", "retail_price", "lead_time_days", "lead_time_weeks",
    "received_date", "days_on_floor", "units_sold", "revenue",
    "on_hand_qty", "on_order_qty", "avg_weekly_units", "sell_through_pct",
    "wos", "cogs", "gross_margin_dollars", "gross_margin_pct",
    "current_imu_pct", "inventory_cost_value", "avg_inventory_cost", "gmroi",
    "assortment_quadrant", "buyer_alert", "suggested_reorder_qty",
    "estimated_po_cost", "estimated_lost_revenue", "dead_stock_value",
]


def safe_div(numerator, denominator, fill: float = 0.0) -> np.ndarray:
    num = np.asarray(numerator, dtype=float)
    den = np.asarray(denominator, dtype=float)
    out = np.full(np.broadcast_shapes(num.shape, den.shape), float(fill), dtype=float)
    np.divide(num, den, out=out, where=(den != 0.0) & np.isfinite(den))
    return out


def _filter_sql(
    categories: list[str] | None,
    seasons: list[str] | None,
    price_tiers: list[str] | None,
) -> tuple[str, list[str]]:
    clauses, params = [], []
    for col, values in (("category", categories), ("season", seasons), ("price_tier", price_tiers)):
        if values is not None:
            placeholders = ", ".join(["?"] * len(values))
            clauses.append(f"p.{col} IN ({placeholders})")
            params.extend(values)
    return ("WHERE " + " AND ".join(clauses), params) if clauses else ("", [])


def _reference_window(conn: sqlite3.Connection) -> tuple[pd.Timestamp, int]:
    min_sale, max_sale = conn.execute("SELECT MIN(date), MAX(date) FROM sales;").fetchone()
    as_of = pd.to_datetime(max_sale) if max_sale else pd.Timestamp(date.today())
    window_days = max((pd.to_datetime(max_sale) - pd.to_datetime(min_sale)).days + 1, 1) if (min_sale and max_sale) else 90
    return as_of, window_days


def get_filter_options(db_path: Path | str = DEFAULT_DB_PATH) -> dict[str, list[str]]:
    target = Path(db_path)
    if not target.exists():
        return {"categories": [], "seasons": [], "price_tiers": []}

    with sqlite3.connect(target) as conn:
        categories = [r[0] for r in conn.execute("SELECT DISTINCT category FROM products ORDER BY category;")]
        seasons = [r[0] for r in conn.execute("SELECT DISTINCT season FROM products ORDER BY season;")]
        raw_tiers = [r[0] for r in conn.execute("SELECT DISTINCT price_tier FROM products ORDER BY price_tier;")]

    tiers = [t for t in PRICE_TIER_ORDER if t in raw_tiers] + sorted(t for t in raw_tiers if t not in PRICE_TIER_ORDER)
    return {"categories": categories, "seasons": seasons, "price_tiers": tiers}


def get_sku_metrics(
    db_path: Path | str = DEFAULT_DB_PATH,
    categories: list[str] | None = None,
    seasons: list[str] | None = None,
    price_tiers: list[str] | None = None,
) -> pd.DataFrame:
    if any(v is not None and len(v) == 0 for v in (categories, seasons, price_tiers)):
        return pd.DataFrame(columns=SKU_METRIC_COLUMNS)

    target = Path(db_path)
    if not target.exists():
        return pd.DataFrame(columns=SKU_METRIC_COLUMNS)

    where_sql, params = _filter_sql(categories, seasons, price_tiers)
    query = f"""
        SELECT
            p.sku_id, p.style_name, p.category, p.price_tier, p.season,
            p.cost_price, p.retail_price, p.lead_time_days, p.received_date,
            COALESCE(i.on_hand_qty, 0) AS on_hand_qty,
            COALESCE(i.on_order_qty, 0) AS on_order_qty,
            COALESCE(s.units_sold, 0) AS units_sold,
            COALESCE(s.revenue, 0.0) AS revenue
        FROM products p
        LEFT JOIN inventory i ON p.sku_id = i.sku_id
        LEFT JOIN (
            SELECT sku_id, SUM(units_sold) AS units_sold, SUM(revenue) AS revenue
            FROM sales
            GROUP BY sku_id
        ) s ON p.sku_id = s.sku_id
        {where_sql}
        ORDER BY p.category, p.sku_id;
    """

    with sqlite3.connect(target) as conn:
        as_of, window_days = _reference_window(conn)
        df = pd.read_sql_query(query, conn, params=params)

    if df.empty:
        return pd.DataFrame(columns=SKU_METRIC_COLUMNS)

    df["days_on_floor"] = np.maximum((as_of - pd.to_datetime(df["received_date"])).dt.days, 1).astype(int)
    active_weeks = np.clip(df["days_on_floor"].to_numpy(float), 1.0, float(window_days)) / 7.0

    units_sold = df["units_sold"].to_numpy(float)
    on_hand = df["on_hand_qty"].to_numpy(float)
    on_order = df["on_order_qty"].to_numpy(float)
    cost = df["cost_price"].to_numpy(float)
    retail = df["retail_price"].to_numpy(float)
    revenue = df["revenue"].to_numpy(float)
    lead_days = df["lead_time_days"].to_numpy(float)

    avg_weekly = safe_div(units_sold, active_weeks, 0.0)
    df["avg_weekly_units"] = np.round(avg_weekly, 2)
    df["sell_through_pct"] = np.round(safe_div(units_sold, units_sold + on_hand, 0.0) * 100.0, 1)

    # Leave WOS as NaN when stock sits at zero velocity so averages do not blow up with inf
    wos = np.full(len(df), np.nan, dtype=float)
    has_sales = avg_weekly > 0.0
    wos[has_sales] = on_hand[has_sales] / avg_weekly[has_sales]
    wos[(~has_sales) & (on_hand == 0.0)] = 0.0
    df["wos"] = np.round(wos, 1)

    lt_weeks = lead_days / 7.0
    df["lead_time_weeks"] = np.round(lt_weeks, 1)

    df["cogs"] = np.round(units_sold * cost, 2)
    df["gross_margin_dollars"] = np.round(revenue - df["cogs"].to_numpy(float), 2)
    df["gross_margin_pct"] = np.round(safe_div(df["gross_margin_dollars"], revenue, 0.0) * 100.0, 1)
    df["current_imu_pct"] = np.round(safe_div(retail - cost, retail, 0.0) * 100.0, 1)

    df["inventory_cost_value"] = np.round(on_hand * cost, 2)
    df["avg_inventory_cost"] = np.round((on_hand + units_sold / 2.0) * cost, 2)
    df["gmroi"] = np.round(safe_div(df["gross_margin_dollars"], df["avg_inventory_cost"], 0.0), 2)

    str_vals = df["sell_through_pct"].to_numpy(float)
    gmroi_vals = df["gmroi"].to_numpy(float)
    df["assortment_quadrant"] = np.select(
        [
            (str_vals >= QUADRANT_STR_BENCHMARK) & (gmroi_vals >= QUADRANT_GMROI_BENCHMARK),
            (str_vals < QUADRANT_STR_BENCHMARK) & (gmroi_vals >= QUADRANT_GMROI_BENCHMARK),
            (str_vals >= QUADRANT_STR_BENCHMARK) & (gmroi_vals < QUADRANT_GMROI_BENCHMARK),
        ],
        ["Stars", "Cash Cows", "Traffic Drivers"],
        default="Capital Traps",
    )

    wos_vals = df["wos"].to_numpy(float)
    is_urgent = (str_vals > 65.0) & np.isfinite(wos_vals) & (wos_vals < lt_weeks)
    is_markdown = (~is_urgent) & (str_vals < 25.0) & (df["days_on_floor"].to_numpy() > 28)

    df["buyer_alert"] = np.select(
        [is_urgent, is_markdown],
        ["URGENT REORDER", "MARKDOWN CANDIDATE"],
        default="HEALTHY",
    )

    raw_reorder = np.ceil((avg_weekly * 6.0) - on_hand - on_order)
    df["suggested_reorder_qty"] = np.where(is_urgent, np.maximum(0, raw_reorder), 0).astype(int)
    df["estimated_po_cost"] = np.round(df["suggested_reorder_qty"] * cost, 2)

    gap_weeks = np.where(is_urgent, np.maximum(0.0, lt_weeks - wos_vals), 0.0)
    df["estimated_lost_revenue"] = np.round(gap_weeks * avg_weekly * retail, 2)
    df["dead_stock_value"] = np.where(is_markdown, df["inventory_cost_value"].to_numpy(float), 0.0).round(2)

    return df[SKU_METRIC_COLUMNS]


def get_kpi_summary(sku_df: pd.DataFrame) -> dict[str, float | int]:
    if sku_df.empty:
        return {
            "total_revenue": 0.0,
            "total_units_sold": 0,
            "overall_gross_margin_pct": 0.0,
            "overall_gmroi": 0.0,
            "portfolio_sell_through_pct": 0.0,
            "at_risk_stockout_revenue": 0.0,
            "trapped_dead_stock_capital": 0.0,
            "urgent_reorder_count": 0,
            "markdown_candidate_count": 0,
            "total_skus": 0,
        }

    rev = float(sku_df["revenue"].sum())
    sold = int(sku_df["units_sold"].sum())
    on_hand = float(sku_df["on_hand_qty"].sum())
    gm_dollars = float(sku_df["gross_margin_dollars"].sum())
    avg_inv_cost = float(sku_df["avg_inventory_cost"].sum())

    return {
        "total_revenue": round(rev, 2),
        "total_units_sold": sold,
        "overall_gross_margin_pct": round(float(safe_div(gm_dollars, rev) * 100.0), 1),
        "overall_gmroi": round(float(safe_div(gm_dollars, avg_inv_cost)), 2),
        "portfolio_sell_through_pct": round(float(safe_div(sold, sold + on_hand) * 100.0), 1),
        "at_risk_stockout_revenue": round(float(sku_df["estimated_lost_revenue"].sum()), 2),
        "trapped_dead_stock_capital": round(float(sku_df["dead_stock_value"].sum()), 2),
        "urgent_reorder_count": int((sku_df["buyer_alert"] == "URGENT REORDER").sum()),
        "markdown_candidate_count": int((sku_df["buyer_alert"] == "MARKDOWN CANDIDATE").sum()),
        "total_skus": int(len(sku_df)),
    }


def simulate_markdown(
    markdown_df: pd.DataFrame,
    discount_pct: float,
    clearance_lift_pct: float = 100.0,
) -> tuple[pd.DataFrame, dict[str, float | int]]:
    if not 0.0 <= float(discount_pct) <= 95.0:
        raise ValueError("discount_pct must be between 0 and 95.")
    if not 0.0 <= float(clearance_lift_pct) <= 500.0:
        raise ValueError("clearance_lift_pct must be between 0 and 500.")

    if markdown_df.empty:
        empty = markdown_df.copy()
        for col, dtype in (
            ("discounted_price", float),
            ("projected_cleared_units", int),
            ("recovered_cash", float),
            ("remaining_trapped_capital", float),
            ("post_markdown_gm_pct", float),
            ("post_markdown_gm_dollars", float),
            ("below_cost", bool),
        ):
            empty[col] = pd.Series(dtype=dtype)
        return empty, {
            "current_trapped_capital": 0.0,
            "recovered_cash": 0.0,
            "remaining_trapped_capital": 0.0,
            "capital_freed_cost": 0.0,
            "total_cleared_units": 0,
            "total_on_hand_units": 0,
            "original_weighted_gm_pct": 0.0,
            "post_markdown_weighted_gm_pct": 0.0,
            "post_markdown_gm_dollars": 0.0,
            "below_cost_sku_count": 0,
        }

    sim = markdown_df.copy()
    retail = sim["retail_price"].to_numpy(float)
    cost = sim["cost_price"].to_numpy(float)
    on_hand = sim["on_hand_qty"].to_numpy(float)
    base_rate = np.clip(sim["sell_through_pct"].to_numpy(float) / 100.0, 0.15, 0.25)

    clear_rate = np.minimum(1.0, base_rate * (1.0 + float(clearance_lift_pct) / 100.0))
    cleared = np.minimum(on_hand, np.round(on_hand * clear_rate)).astype(int)
    discounted = np.round(retail * (1.0 - float(discount_pct) / 100.0), 2)

    recovered = np.round(cleared * discounted, 2)
    remaining = np.round((on_hand - cleared) * cost, 2)
    gm_dollars = np.round(cleared * (discounted - cost), 2)

    sim["discounted_price"] = discounted
    sim["projected_cleared_units"] = cleared
    sim["recovered_cash"] = recovered
    sim["remaining_trapped_capital"] = remaining
    sim["post_markdown_gm_pct"] = np.round(safe_div(discounted - cost, discounted) * 100.0, 1)
    sim["post_markdown_gm_dollars"] = gm_dollars
    sim["below_cost"] = discounted < cost

    trapped_now = float((on_hand * cost).sum())
    orig_rev = float((cleared * retail).sum())
    orig_gm = float((cleared * (retail - cost)).sum())
    rec_total = float(recovered.sum())
    rem_total = float(remaining.sum())
    gm_total = float(gm_dollars.sum())

    return sim, {
        "current_trapped_capital": round(trapped_now, 2),
        "recovered_cash": round(rec_total, 2),
        "remaining_trapped_capital": round(rem_total, 2),
        "capital_freed_cost": round(trapped_now - rem_total, 2),
        "total_cleared_units": int(cleared.sum()),
        "total_on_hand_units": int(on_hand.sum()),
        "original_weighted_gm_pct": round(float(safe_div(orig_gm, orig_rev) * 100.0), 1),
        "post_markdown_weighted_gm_pct": round(float(safe_div(gm_total, rec_total) * 100.0), 1),
        "post_markdown_gm_dollars": round(gm_total, 2),
        "below_cost_sku_count": int(sim["below_cost"].sum()),
    }


def _group_summary(sku_df: pd.DataFrame, group_col: str) -> pd.DataFrame:
    cols = [
        group_col, "sku_count", "units_sold", "on_hand_qty", "revenue",
        "gross_margin_dollars", "sell_through_pct", "gross_margin_pct", "gmroi",
        "avg_wos", "urgent_reorder_count", "markdown_candidate_count",
        "estimated_lost_revenue", "dead_stock_value",
    ]
    if sku_df.empty:
        return pd.DataFrame(columns=cols)

    work = sku_df.copy()
    work["_urgent"] = (work["buyer_alert"] == "URGENT REORDER").astype(int)
    work["_markdown"] = (work["buyer_alert"] == "MARKDOWN CANDIDATE").astype(int)

    grouped = work.groupby(group_col, observed=False, as_index=False).agg(
        sku_count=("sku_id", "count"),
        units_sold=("units_sold", "sum"),
        on_hand_qty=("on_hand_qty", "sum"),
        revenue=("revenue", "sum"),
        gross_margin_dollars=("gross_margin_dollars", "sum"),
        avg_inventory_cost=("avg_inventory_cost", "sum"),
        urgent_reorder_count=("_urgent", "sum"),
        markdown_candidate_count=("_markdown", "sum"),
        estimated_lost_revenue=("estimated_lost_revenue", "sum"),
        dead_stock_value=("dead_stock_value", "sum"),
        avg_wos=("wos", "mean"),
    )

    grouped["sell_through_pct"] = np.round(
        safe_div(grouped["units_sold"], grouped["units_sold"] + grouped["on_hand_qty"]) * 100.0, 1
    )
    grouped["gross_margin_pct"] = np.round(
        safe_div(grouped["gross_margin_dollars"], grouped["revenue"]) * 100.0, 1
    )
    grouped["gmroi"] = np.round(
        safe_div(grouped["gross_margin_dollars"], grouped["avg_inventory_cost"]), 2
    )
    grouped["avg_wos"] = grouped["avg_wos"].round(1)
    for money_col in ("revenue", "gross_margin_dollars", "estimated_lost_revenue", "dead_stock_value"):
        grouped[money_col] = grouped[money_col].round(2)

    return grouped[cols]


def get_category_summary(sku_df: pd.DataFrame) -> pd.DataFrame:
    df = _group_summary(sku_df, "category")
    return df.sort_values("revenue", ascending=False).reset_index(drop=True) if not df.empty else df


def get_price_tier_summary(sku_df: pd.DataFrame) -> pd.DataFrame:
    df = _group_summary(sku_df, "price_tier")
    if df.empty:
        return df
    rank = {t: i for i, t in enumerate(PRICE_TIER_ORDER)}
    df["_ord"] = df["price_tier"].map(lambda t: rank.get(str(t), 99))
    return df.sort_values(["_ord", "price_tier"]).drop(columns=["_ord"]).reset_index(drop=True)
