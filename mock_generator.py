"""Generate 90-day fashion retail CSV fixtures (products, sales, inventory)."""

import argparse
from datetime import date, timedelta
from pathlib import Path
import numpy as np
import pandas as pd

_HERE = Path(__file__).resolve().parent
PROJECT_ROOT = _HERE.parent if _HERE.name == "src" else _HERE
DEFAULT_DATA_DIR = PROJECT_ROOT / "data"

PRICE_TIERS = ["Entry", "Core", "Premium"]
PRICE_TIER_WEIGHTS = [0.30, 0.45, 0.25]

SEASONS = ["Spring/Summer", "Fall/Winter", "Resort", "All-Season"]
SEASON_WEIGHTS = [0.30, 0.30, 0.15, 0.25]

CATEGORY_CONFIG = {
    "Tops": {
        "prefix": "TOP",
        "weight": 38 / 150,
        "tier_ranges": {"Entry": (38.0, 68.0), "Core": (72.0, 118.0), "Premium": (125.0, 175.0)},
        "cost_ratio": (0.28, 0.42),
        "fabrics": [
            "Organic Cotton", "Silk Charmeuse", "Ribbed Knit", "Linen Blend",
            "Cashmere", "Poplin", "Fine Merino", "Modal Jersey", "Satin",
        ],
        "silhouettes": [
            "Crewneck Tee", "Camp Shirt", "Mockneck Bodysuit", "Button-Down",
            "Wrap Blouse", "Cropped Cardigan", "Boxy Sweater", "Cami Tank",
        ],
    },
    "Denim": {
        "prefix": "DEN",
        "weight": 28 / 150,
        "tier_ranges": {"Entry": (78.0, 115.0), "Core": (122.0, 175.0), "Premium": (185.0, 248.0)},
        "cost_ratio": (0.29, 0.43),
        "fabrics": [
            "Vintage Rigid", "Stretch Selvedge", "Organic Indigo", "Coated",
            "Raw Hem", "Lightweight Chambray", "Sculpting Stretch",
        ],
        "silhouettes": [
            "90s Straight Jean", "Wide-Leg Trouser Jean", "High-Rise Skinny",
            "Relaxed Boyfriend Jean", "Barrel Leg Jean", "Cropped Flare",
            "Utility Cargo Jean",
        ],
    },
    "Outerwear": {
        "prefix": "OUT",
        "weight": 24 / 150,
        "tier_ranges": {"Entry": (145.0, 210.0), "Core": (220.0, 315.0), "Premium": (325.0, 460.0)},
        "cost_ratio": (0.31, 0.45),
        "fabrics": [
            "Double-Faced Wool", "Waterproof Twill", "Pebbled Vegan Leather",
            "Quilted Nylon", "Brushed Alpaca", "Cotton Gabardine", "Shearling",
        ],
        "silhouettes": [
            "Belted Trench", "Oversized Blazer", "Cropped Moto Jacket",
            "Longline Overcoat", "Puffer Vest", "Barn Jacket", "Bomber Jacket",
        ],
    },
    "Dresses": {
        "prefix": "DRS",
        "weight": 32 / 150,
        "tier_ranges": {"Entry": (75.0, 120.0), "Core": (128.0, 195.0), "Premium": (205.0, 295.0)},
        "cost_ratio": (0.27, 0.41),
        "fabrics": [
            "Bias-Cut Silk", "Pleated Georgette", "Tiered Poplin", "Ponte Knit",
            "Smocked Linen", "Crepe de Chine", "Velvet", "Eyelet Cotton",
        ],
        "silhouettes": [
            "Midi Slip Dress", "Wrap Shirtdress", "A-Line Sundress",
            "Column Maxi Dress", "Fit-and-Flare Mini", "Ruffled Cocktail Dress",
            "Ribbed Sweater Dress",
        ],
    },
    "Accessories": {
        "prefix": "ACC",
        "weight": 28 / 150,
        "tier_ranges": {"Entry": (28.0, 58.0), "Core": (65.0, 115.0), "Premium": (125.0, 185.0)},
        "cost_ratio": (0.25, 0.39),
        "fabrics": [
            "Full-Grain Leather", "Suede", "Brushed Cashmere", "Woven Raffia",
            "Recycled Acetate", "Gold-Plated Brass", "Silk Twill",
        ],
        "silhouettes": [
            "Crossbody Bag", "Sculpted Belt", "Oversized Scarf", "Market Tote",
            "Cat-Eye Sunglasses", "Chunky Hoop Earrings", "Baseball Cap",
        ],
    },
}

COLORWAYS = [
    "Ivory", "Espresso", "Noir", "Oatmeal", "Cobalt", "Sage",
    "Burgundy", "Slate", "Camel", "Ecru", "Navy", "Terracotta",
]


def _allocate_category_counts(num_skus: int) -> dict[str, int]:
    categories = list(CATEGORY_CONFIG)
    raw = [num_skus * CATEGORY_CONFIG[c]["weight"] for c in categories]
    counts = [int(np.floor(x)) for x in raw]
    order = sorted(range(len(categories)), key=lambda i: raw[i] - counts[i], reverse=True)
    for i in order[: num_skus - sum(counts)]:
        counts[i] += 1
    return dict(zip(categories, counts))


def _snap_retail_price(raw_price: float) -> float:
    base = int(round(raw_price))
    rem = base % 10
    if rem <= 2:
        snapped = base - rem
    elif rem <= 6:
        snapped = base - rem + 5
    else:
        snapped = base - rem + 8
    return float(max(18, snapped))


def _unique_style_name(rng: np.random.Generator, category: str, used: set[str]) -> str:
    cfg = CATEGORY_CONFIG[category]
    for _ in range(100):
        name = f"{rng.choice(cfg['fabrics'])} {rng.choice(cfg['silhouettes'])} - {rng.choice(COLORWAYS)}"
        if name not in used:
            used.add(name)
            return name

    fallback = f"{rng.choice(cfg['fabrics'])} {rng.choice(cfg['silhouettes'])} #{len(used) + 1}"
    used.add(fallback)
    return fallback


def generate_mock_data(
    output_dir: Path | str = DEFAULT_DATA_DIR,
    num_skus: int = 150,
    days: int = 90,
    seed: int = 42,
    as_of_date: date | None = None,
) -> dict[str, Path | int]:
    if num_skus < 10:
        raise ValueError("num_skus must be at least 10.")
    if days < 14:
        raise ValueError("days must be at least 14.")

    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    rng = np.random.default_rng(seed)
    ref_date = as_of_date or date.today()
    start_date = ref_date - timedelta(days=days - 1)
    all_dates = [start_date + timedelta(days=offset) for offset in range(days)]

    # Split assortment into ~15% fast-moving bestsellers, ~20% aging slow-movers, ~65% core
    n_viral = round(num_skus * 0.15)
    n_slow = round(num_skus * 0.20)
    archetypes = ["viral"] * n_viral + ["slow"] * n_slow + ["core"] * (num_skus - n_viral - n_slow)
    rng.shuffle(archetypes)

    slow_idxs = [i for i, kind in enumerate(archetypes) if kind == "slow"]
    zero_sale_idxs = set(slow_idxs[: min(2, len(slow_idxs))])

    core_idxs = [i for i, kind in enumerate(archetypes) if kind == "core"]
    new_arrival_idxs = set(core_idxs[: min(10, max(1, len(core_idxs) // 10))])

    sku_categories = [
        cat for cat, count in _allocate_category_counts(num_skus).items() for _ in range(count)
    ]
    cat_seq = {cat: 0 for cat in CATEGORY_CONFIG}
    used_names: set[str] = set()

    products, sales, inventory = [], [], []

    for idx in range(num_skus):
        category = sku_categories[idx]
        archetype = archetypes[idx]
        cfg = CATEGORY_CONFIG[category]
        cat_seq[category] += 1

        sku_id = f"SKU-{cfg['prefix']}-{cat_seq[category]:03d}"
        style_name = _unique_style_name(rng, category, used_names)
        price_tier = str(rng.choice(PRICE_TIERS, p=PRICE_TIER_WEIGHTS))
        season = str(rng.choice(SEASONS, p=SEASON_WEIGHTS))

        low_r, high_r = cfg["tier_ranges"][price_tier]
        retail_price = _snap_retail_price(float(rng.uniform(low_r, high_r)))

        low_c, high_c = cfg["cost_ratio"]
        if archetype == "core" and rng.random() < 0.25:
            cost_ratio = float(rng.uniform(0.46, 0.56))
        else:
            cost_ratio = float(rng.uniform(low_c, high_c))
        cost_price = round(retail_price * cost_ratio, 2)

        if archetype == "viral":
            floor_days = int(rng.integers(40, min(86, days)))
            lead_time_days = int(rng.integers(28, 57))
            daily_demand = float(rng.uniform(2.8, 6.5))
        elif archetype == "slow":
            floor_days = int(rng.integers(38, days + 1))
            lead_time_days = int(rng.integers(14, 43))
            daily_demand = 0.0 if idx in zero_sale_idxs else float(rng.uniform(0.05, 0.24))
        elif idx in new_arrival_idxs:
            floor_days = int(rng.integers(7, 25))
            lead_time_days = int(rng.integers(14, 36))
            daily_demand = float(rng.uniform(0.7, 1.8))
        else:
            floor_days = int(rng.integers(30, days + 1))
            lead_time_days = int(rng.integers(14, 36))
            daily_demand = float(rng.uniform(0.6, 2.0))

        received_date = ref_date - timedelta(days=floor_days)
        products.append(
            {
                "sku_id": sku_id,
                "style_name": style_name,
                "category": category,
                "price_tier": price_tier,
                "season": season,
                "cost_price": cost_price,
                "retail_price": retail_price,
                "lead_time_days": lead_time_days,
                "received_date": received_date.isoformat(),
            }
        )

        total_sold = 0
        for sale_dt in all_dates:
            if sale_dt < received_date or daily_demand <= 0.0:
                continue
            units = int(rng.poisson(daily_demand * (1.30 if sale_dt.weekday() >= 4 else 0.92)))
            if units <= 0:
                continue
            unit_price = round(retail_price * 0.85, 2) if rng.random() < 0.14 else retail_price
            total_sold += units
            sales.append(
                {
                    "date": sale_dt.isoformat(),
                    "sku_id": sku_id,
                    "units_sold": units,
                    "revenue": round(units * unit_price, 2),
                }
            )

        if total_sold == 0 and idx not in zero_sale_idxs and archetype in {"viral", "slow"}:
            total_sold = 25 if archetype == "viral" else 2
            sales.append(
                {
                    "date": max(start_date, received_date).isoformat(),
                    "sku_id": sku_id,
                    "units_sold": total_sold,
                    "revenue": round(total_sold * retail_price, 2),
                }
            )

        active_weeks = min(floor_days, days) / 7.0
        avg_weekly = total_sold / max(active_weeks, 1.0 / 7.0)
        lt_weeks = lead_time_days / 7.0

        if archetype == "viral":
            target_wos = float(rng.uniform(0.30, 0.55)) * min(lt_weeks, 4.0)
            cap = max(
                1,
                min(
                    int(np.floor(0.35 * total_sold)),
                    int(np.floor(0.70 * lt_weeks * avg_weekly)),
                    int(np.floor(3.0 * avg_weekly)),
                ),
            )
            on_hand = int(np.clip(round(target_wos * avg_weekly), 1, cap))
            on_order = (
                int(round(float(rng.uniform(0.4, 1.0)) * avg_weekly))
                if rng.random() < 0.25 and avg_weekly > 2
                else 0
            )
        elif archetype == "slow":
            on_hand = (
                int(rng.integers(65, 145))
                if total_sold == 0
                else max(75, int(np.ceil(total_sold * float(rng.uniform(4.5, 9.0)))))
            )
            on_order = 0
        else:
            if total_sold == 0:
                on_hand = int(rng.integers(25, 55))
            else:
                target_str = float(rng.uniform(0.32, 0.62))
                on_hand = max(12, int(round(total_sold * (1.0 - target_str) / target_str)))
            on_order = int(rng.integers(5, 25)) if rng.random() < 0.25 else 0

        inventory.append({"sku_id": sku_id, "on_hand_qty": on_hand, "on_order_qty": on_order})

    products_path = out_path / "products.csv"
    sales_path = out_path / "sales.csv"
    inventory_path = out_path / "inventory.csv"

    pd.DataFrame(products).to_csv(products_path, index=False)
    pd.DataFrame(sales).sort_values(["date", "sku_id"]).to_csv(sales_path, index=False)
    pd.DataFrame(inventory).to_csv(inventory_path, index=False)

    return {
        "products_path": products_path,
        "sales_path": sales_path,
        "inventory_path": inventory_path,
        "products_count": len(products),
        "sales_count": len(sales),
        "inventory_count": len(inventory),
        "viral_target_count": n_viral,
        "slow_target_count": n_slow,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate 90-day retail CSVs.")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--skus", type=int, default=150)
    parser.add_argument("--days", type=int, default=90)
    args = parser.parse_args()

    summary = generate_mock_data(num_skus=args.skus, days=args.days, seed=args.seed)
    print(
        f"Generated {summary['products_count']} SKUs, "
        f"{summary['sales_count']} sales rows, "
        f"{summary['inventory_count']} inventory rows in {DEFAULT_DATA_DIR}"
    )


if __name__ == "__main__":
    main()
