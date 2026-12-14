# SELVEDGE — Retail Sales & Inventory Intelligence

A lightweight Python, SQLite, and Streamlit buying workbench for fashion retail teams. Replaces Monday morning spreadsheet lookups with SQL-backed sell-through tracking, reorder sizing, markdown margin simulation, and GMROI assortment mapping.

## Project Structure

```text
retail-inventory-intelligence/
├── .streamlit/
│   └── config.toml        # Base Streamlit theme defaults
├── data/                  # Generated or uploaded CSVs (git-ignored)
├── database/
│   └── schema.sql         # SQLite tables and indexes
├── src/
│   ├── mock_generator.py  # Generates 90-day fashion retail CSVs
│   ├── ingest.py          # Validates and loads CSVs into SQLite
│   └── metrics.py         # Computes retail KPIs, alerts, and simulations
├── app.py                 # Streamlit UI (Swiss grid, Light & Dark themes)
├── requirements.txt
└── README.md
```

## Retail Metrics & Alert Logic

| Metric / Alert | Definition |
| :--- | :--- |
| **Sell-Through Rate (STR %)** | `units_sold / (units_sold + on_hand_qty)` |
| **Weeks of Supply (WOS)** | `on_hand_qty / avg_weekly_units` (returns `NaN` when zero sales & stock > 0) |
| **Gross Margin %** | `(revenue - units_sold * cost_price) / revenue` |
| **GMROI** | `gross_margin_dollars / ((on_hand_qty + units_sold / 2) * cost_price)` |
| **Urgent Reorder** | `STR > 65%` and `WOS < (lead_time_days / 7)`; suggests 6-week net PO qty |
| **Markdown Candidate** | `STR < 25%` and `days_on_floor > 28`; tracks dead stock cost (`on_hand * cost`) |

## Quickstart

Requires **Python 3.10+**.

```bash
git clone <your-repo-url>
cd retail-inventory-intelligence

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Generate 90-day demo data and build database/retail_intel.db
python -m src.mock_generator
python -m src.ingest

# Launch the dashboard
streamlit run app.py
```

The dashboard also auto-generates demo data on first launch if `database/retail_intel.db` does not exist yet.

## Custom CSV Uploads

You can upload your own data from the sidebar using three CSV files:

- **`products.csv`**: `sku_id`, `style_name`, `category`, `price_tier` *(optional)*, `season`, `cost_price`, `retail_price`, `lead_time_days`, `received_date`
- **`sales.csv`**: `date`, `sku_id`, `units_sold`, `revenue` *(optional)*
- **`inventory.csv`**: `sku_id`, `on_hand_qty`, `on_order_qty` *(optional)*

## License

[MIT](LICENSE)
