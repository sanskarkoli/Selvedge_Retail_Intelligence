# SELVEDGE — Retail Sales & Inventory Intelligence

**Live App:** [selvedgeretailintelligence-hb5xuncbzdtwr6jzvwbzwt.streamlit.app](https://selvedgeretailintelligence-hb5xuncbzdtwr6jzvwbzwt.streamlit.app/)

**SELVEDGE** is a simple, visual decision tool built for **fashion retail buyers and merchandisers**.  
Instead of spending Monday mornings wrestling with messy spreadsheets, a buyer opens this dashboard to immediately see **what to reorder, what to discount, and where their money is working hardest**.

---

## The 5 Buyer Problems It Solves

### 1. Running Out of Bestsellers (Stockouts)
- **The problem:** When a popular jacket or jean sells fast, shelves can go empty before a new vendor shipment arrives—losing full-price sales.
- **How SELVEDGE solves it:** It watches every item's **Sell-Through %** and **Weeks of Supply (WOS)** against the vendor's delivery lead time. If an item is over **65% sold** and will run out before a restock can arrive, it flags **`URGENT REORDER`**, calculates the exact **At-Risk Revenue**, and suggests a **6-week reorder quantity** (subtracting stock already on hand and on order).

### 2. Cash Stuck in Slow-Moving Clothes (Dead Stock)
- **The problem:** Unsold items sitting on the floor tie up store cash that could be spent on fresh, trending styles.
- **How SELVEDGE solves it:** Any item sitting in the store for **more than 28 days** with **less than 25% sell-through** is flagged as a **`MARKDOWN CANDIDATE`**. The top banner totals the exact **Dead Stock Capital ($)** trapped in those items.

### 3. Losing Profit from Guessing Discounts (Margin Erosion)
- **The problem:** Buyers often guess *"let's do 40% off everything"* without knowing how much profit they are giving away—or whether they are selling items below cost.
- **How SELVEDGE solves it:** Tab 2 includes two live sliders (**Discount Depth: 10%–60% off** and **Projected Clearance Lift**). Move them to immediately see **Recovered Cash**, **Remaining Trapped Capital**, and the **New Gross Margin %**, plus an automatic warning if any item drops below wholesale cost.

### 4. Buying by "Gut Feel" (Assortment Imbalance)
- **The problem:** It is hard to see which categories and price levels actually earn money versus which ones just look busy.
- **How SELVEDGE solves it:** Tab 3 draws a **4-Quadrant Matrix** comparing **Sell-Through %** vs. **GMROI** (how much profit each inventory dollar earns back):
  - **Stars:** Sell fast and make great profit → *buy more of these*
  - **Cash Cows:** Steady profit, slower pace → *keep healthy stock*
  - **Traffic Drivers:** Sell fast, lower margin → *watch costs/pricing*
  - **Capital Traps:** Sell slow and earn little → *clear out and cut next season*
  It also compares **Entry**, **Core**, and **Premium** price tiers side by side.

### 5. "Monday Morning" Spreadsheet Fatigue
- **The problem:** Copying CSVs, fixing broken `VLOOKUP`s, and formatting tables every week wastes hours.
- **How SELVEDGE solves it:** Upload your 3 CSVs (or use the built-in 90-day demo data), and the app validates everything, loads it into SQLite, computes every KPI automatically, and gives you 1-click CSV downloads for your **Vendor Reorder PO** and **Markdown Plan**.

---

## How the App Works (Head to Toe)

1. **Sample Store Data (`src/mock_generator.py`)**  
   Creates 90 days of realistic fashion store data for **150 items** across *Tops, Denim, Outerwear, Dresses,* and *Accessories* (and *Entry, Core, Premium* price tiers), intentionally including fast-selling stockout risks and aging slow-movers.

2. **Data Checker & Database (`src/ingest.py` + `database/schema.sql`)**  
   Checks uploaded CSVs for missing columns, bad dates, or negative numbers, then saves everything cleanly into a single local SQLite database (`retail_intel.db`).

3. **Retail Math Engine (`src/metrics.py`)**  
   Calculates every buyer metric safely (without crashing on zero-sale items) and generates the reorder and markdown action lists.

4. **Interactive Dashboard (`app.py`)**  
   - **Sidebar:** Switch between **Light** and **Dark** themes, toggle currency between **INR (₹)** (auto-converted using live USD → INR web exchange rates with Lakh/Crore formatting) and **USD ($)**, filter by *Category*, *Season*, and *Price Tier*, regenerate demo data, or upload your own CSVs.
   - **Top KPI Strip:** Shows Total Revenue, Gross Margin %, Portfolio Sell-Through %, At-Risk Stockout Revenue, and Trapped Dead Stock Capital.
   - **3 Action Tabs:** `01 / Stockout Prevention`, `02 / Dead Stock & Markdown`, and `03 / Assortment & GMROI`.

---

## Simple Retail Math Cheat Sheet

| Metric | Plain-English Meaning |
| :--- | :--- |
| **Sell-Through Rate (STR %)** | Out of all stock we had (`Sold + On Hand`), what percentage actually sold? |
| **Weeks of Supply (WOS)** | At our current weekly selling speed, how many weeks until the shelf is empty? |
| **Gross Margin %** | Out of every dollar of sales, how much profit stays after paying the product cost? |
| **GMROI** | For every `$1` invested in inventory cost, how many dollars of gross margin came back? |

---

## Project Structure

```text
retail-inventory-intelligence/
├── .streamlit/
│   └── config.toml        # Base Streamlit theme settings
├── data/                  # Generated or uploaded CSV files
├── database/
│   └── schema.sql         # SQLite table definitions
├── src/
│   ├── mock_generator.py  # Generates 90-day fashion retail CSVs
│   ├── ingest.py          # Validates and loads CSVs into SQLite
│   └── metrics.py         # Calculates KPIs, alerts, and simulations
├── app.py                 # Main Streamlit dashboard UI
├── requirements.txt       # Python dependencies
└── README.md
```

---

## Run It Yourself (Local Setup)

Requires **Python 3.10+**.

```bash
git clone https://github.com/sanskarkoli/Selvedge_Retail_Intelligence.git
cd Selvedge_Retail_Intelligence

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

streamlit run app.py
```

*(On first launch, the app automatically creates the 90-day demo dataset and SQLite database for you.)*

### Using Your Own Store Data (Custom CSV Upload)
In the sidebar under **Upload Custom CSVs**, upload these three files:
- **`products.csv`**: `sku_id`, `style_name`, `category`, `price_tier` *(optional)*, `season`, `cost_price`, `retail_price`, `lead_time_days`, `received_date`
- **`sales.csv`**: `date`, `sku_id`, `units_sold`, `revenue` *(optional)*
- **`inventory.csv`**: `sku_id`, `on_hand_qty`, `on_order_qty` *(optional)*

---

## License

[MIT](LICENSE)
