"""SELVEDGE — Retail Sales & Inventory Intelligence Buyer Workbench."""

from datetime import date
import html
import json
from pathlib import Path
import sys
import time
import urllib.request
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

try:
    from src.ingest import (
        DEFAULT_DATA_DIR,
        DEFAULT_DB_PATH,
        database_has_data,
        ingest_dataframes,
        ingest_from_csv,
    )
    from src.metrics import (
        QUADRANT_GMROI_BENCHMARK,
        QUADRANT_STR_BENCHMARK,
        get_category_summary,
        get_filter_options,
        get_kpi_summary,
        get_price_tier_summary,
        get_sku_metrics,
        simulate_markdown,
    )
    from src.mock_generator import generate_mock_data
except ModuleNotFoundError:
    from ingest import (
        DEFAULT_DATA_DIR,
        DEFAULT_DB_PATH,
        database_has_data,
        ingest_dataframes,
        ingest_from_csv,
    )
    from metrics import (
        QUADRANT_GMROI_BENCHMARK,
        QUADRANT_STR_BENCHMARK,
        get_category_summary,
        get_filter_options,
        get_kpi_summary,
        get_price_tier_summary,
        get_sku_metrics,
        simulate_markdown,
    )
    from mock_generator import generate_mock_data

st.set_page_config(
    page_title="SELVEDGE | Retail Sales & Inventory Intelligence",
    layout="wide",
    initial_sidebar_state="expanded",
)

THEMES = {
    "Light": {
        "bg": "#F4F2EC",
        "surface": "#FFFFFF",
        "surface_alt": "#E7E4DC",
        "ink": "#0B0C0E",
        "muted": "#2A2B2E",
        "border": "#C4C1B8",
        "border_strong": "#0B0C0E",
        "grid": "rgba(11, 12, 14, 0.12)",
        "crosshair": "rgba(11, 12, 14, 0.45)",
        "bar_primary": "#0B0C0E",
        "accent_vermilion": "#E02D16",
        "text_vermilion": "#B81D0A",
        "accent_ochre": "#D68000",
        "text_ochre": "#854C00",
        "accent_emerald": "#008A48",
        "text_emerald": "#006636",
        "accent_cobalt": "#1E40FF",
        "text_cobalt": "#1331C4",
        "neutral_bar": "#4A4C52",
        "tag_bg": "#0B0C0E",
        "tag_fg": "#F4F2EC",
    },
    "Dark": {
        "bg": "#0B0C0F",
        "surface": "#14161B",
        "surface_alt": "#1C1F26",
        "ink": "#F7F6F1",
        "muted": "#D8D9E0",
        "border": "#3A3F4B",
        "border_strong": "#F7F6F1",
        "grid": "rgba(247, 246, 241, 0.14)",
        "crosshair": "rgba(247, 246, 241, 0.45)",
        "bar_primary": "#E8E7E0",
        "accent_vermilion": "#FF5238",
        "text_vermilion": "#FF8A7A",
        "accent_ochre": "#FFB82E",
        "text_ochre": "#FFD166",
        "accent_emerald": "#22E082",
        "text_emerald": "#54F0A0",
        "accent_cobalt": "#5E82FF",
        "text_cobalt": "#8CA8FF",
        "neutral_bar": "#9DA2AE",
        "tag_bg": "#F7F6F1",
        "tag_fg": "#0B0C0F",
    },
}


def inject_swiss_styles(t: dict[str, str]) -> None:
    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400;500;600&family=Space+Grotesk:wght@500;600;700&display=swap');

        #MainMenu {{visibility: hidden;}}
        footer {{visibility: hidden;}}
        [data-testid="stAppDeployButton"] {{display: none;}}

        .stApp, [data-testid="stAppViewContainer"] {{
            background-color: {t['bg']};
            color: {t['ink']};
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        }}

        [data-testid="stHeader"] {{
            background: transparent;
        }}

        [data-testid="stHeader"] button,
        [data-testid="stSidebarCollapseButton"],
        [data-testid="stExpandSidebarButton"],
        [data-testid="stHeader"] button svg,
        [data-testid="stSidebarCollapseButton"] svg,
        [data-testid="stExpandSidebarButton"] svg {{
            color: {t['ink']} !important;
            fill: {t['ink']} !important;
        }}

        [data-testid="stMainBlockContainer"],
        .block-container {{
            padding-top: 3.4rem;
            padding-bottom: 3rem;
            padding-left: 2rem;
            padding-right: 2rem;
            max-width: 100%;
        }}

        /* Sidebar */
        section[data-testid="stSidebar"] {{
            background-color: {t['surface_alt']};
            border-right: 1px solid {t['border']};
        }}

        section[data-testid="stSidebar"] p,
        section[data-testid="stSidebar"] span,
        section[data-testid="stSidebar"] label,
        section[data-testid="stSidebar"] strong {{
            color: {t['ink']};
        }}

        section[data-testid="stSidebar"] hr {{
            border-color: {t['border']} !important;
        }}

        /* Radio Controls */
        [data-testid="stRadio"] [role="radiogroup"] label {{
            color: {t['ink']} !important;
            font-weight: 500;
        }}

        [data-testid="stRadio"] [data-baseweb="radio"] > div:first-child {{
            background-color: {t['surface']} !important;
            border: 2px solid {t['border_strong']} !important;
        }}

        [data-testid="stRadio"] [data-baseweb="radio"] > div:first-child > div {{
            background-color: transparent !important;
        }}

        [data-testid="stRadio"] [data-baseweb="radio"]:has(input:checked) > div:first-child {{
            background-color: {t['accent_vermilion']} !important;
            border-color: {t['accent_vermilion']} !important;
        }}

        [data-testid="stRadio"] [data-baseweb="radio"]:has(input:checked) > div:first-child > div {{
            background-color: #FFFFFF !important;
        }}

        /* Multiselect & Dropdown Popovers */
        section[data-testid="stSidebar"] [data-baseweb="select"] > div {{
            background-color: {t['surface']};
            border-color: {t['border']};
            border-radius: 2px;
            max-height: none;
            overflow: visible;
            color: {t['ink']} !important;
        }}

        section[data-testid="stSidebar"] [data-baseweb="select"] input,
        section[data-testid="stSidebar"] [data-baseweb="select"] svg {{
            color: {t['ink']} !important;
            fill: {t['ink']} !important;
        }}

        [data-baseweb="popover"],
        [data-baseweb="popover"] > div,
        ul[role="listbox"] {{
            background-color: {t['surface']} !important;
            border: 1px solid {t['border_strong']} !important;
            color: {t['ink']} !important;
        }}

        li[role="option"] {{
            background-color: {t['surface']} !important;
            color: {t['ink']} !important;
        }}

        li[role="option"]:hover,
        li[role="option"][aria-selected="true"] {{
            background-color: {t['surface_alt']} !important;
            color: {t['ink']} !important;
        }}

        section[data-testid="stSidebar"] [data-baseweb="tag"] {{
            background-color: {t['tag_bg']};
            color: {t['tag_fg']};
            border-radius: 2px;
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.72rem;
            margin: 2px 4px 2px 0;
        }}

        section[data-testid="stSidebar"] [data-baseweb="tag"] span,
        section[data-testid="stSidebar"] [data-baseweb="tag"] svg {{
            color: {t['tag_fg']} !important;
            fill: {t['tag_fg']} !important;
        }}

        /* Buttons, Expanders, Captions & Dropzone */
        .stButton > button,
        .stDownloadButton > button {{
            border-radius: 2px !important;
            font-family: 'JetBrains Mono', monospace !important;
            font-size: 0.78rem !important;
            font-weight: 600 !important;
            letter-spacing: 0.03em;
            text-transform: uppercase;
            border: 1.5px solid {t['border_strong']} !important;
            background-color: {t['surface']} !important;
            color: {t['ink']} !important;
            transition: background-color 0.15s ease, color 0.15s ease, border-color 0.15s ease;
        }}

        .stDownloadButton > button[kind="primary"] {{
            background-color: {t['ink']} !important;
            color: {t['bg']} !important;
            border: 1.5px solid {t['ink']} !important;
            font-weight: 600 !important;
        }}

        .stButton > button:hover,
        .stDownloadButton > button:hover {{
            background-color: {t['surface_alt']} !important;
            color: {t['ink']} !important;
            opacity: 1 !important;
        }}

        .stDownloadButton > button[kind="primary"]:hover {{
            background-color: {t['accent_vermilion']} !important;
            border-color: {t['accent_vermilion']} !important;
            color: #FFFFFF !important;
            opacity: 1 !important;
        }}

        [data-testid="stExpander"],
        [data-testid="stExpander"] details {{
            background-color: {t['surface']} !important;
            border: 1px solid {t['border']} !important;
            border-radius: 2px;
        }}

        [data-testid="stExpander"] summary,
        [data-testid="stExpander"] summary:hover,
        [data-testid="stExpander"] summary:focus,
        [data-testid="stExpander"] details[open] > summary {{
            background-color: {t['surface']} !important;
            color: {t['ink']} !important;
        }}

        [data-testid="stExpander"] summary *,
        [data-testid="stExpander"] p,
        [data-testid="stExpander"] label {{
            color: {t['ink']} !important;
            opacity: 1 !important;
        }}

        [data-testid="stExpander"] svg {{
            fill: {t['ink']} !important;
            color: {t['ink']} !important;
        }}

        [data-testid="stCaptionContainer"],
        [data-testid="stCaptionContainer"] p,
        [data-testid="stCaptionContainer"] span {{
            color: {t['muted']} !important;
            opacity: 1 !important;
        }}

        .stApp code,
        section[data-testid="stSidebar"] code {{
            background-color: {t['surface_alt']} !important;
            color: {t['ink']} !important;
            border: 1px solid {t['border']} !important;
            padding: 1px 4px;
            border-radius: 2px;
            opacity: 1 !important;
            font-weight: 600;
        }}

        [data-testid="stFileUploaderDropzone"] {{
            background-color: {t['bg']} !important;
            border: 1px dashed {t['border_strong']} !important;
            color: {t['ink']} !important;
        }}

        [data-testid="stFileUploaderDropzone"] span,
        [data-testid="stFileUploaderDropzone"] small,
        [data-testid="stFileUploaderDropzone"] p,
        [data-testid="stFileUploaderDropzone"] svg {{
            color: {t['ink']} !important;
            fill: {t['ink']} !important;
        }}

        [data-testid="stFileUploaderDropzone"] button {{
            background-color: {t['surface']} !important;
            color: {t['ink']} !important;
            border: 1px solid {t['border_strong']} !important;
        }}

        /* Swiss Masthead & Stepped Registration Bar */
        .swiss-masthead-wrap {{
            margin-bottom: 1.25rem;
        }}

        .swiss-reg-bar {{
            display: grid;
            grid-template-columns: 48fr 22fr 16fr 14fr;
            height: 4px;
            margin-bottom: 0.7rem;
        }}

        .swiss-reg-ink {{ background-color: {t['border_strong']}; }}
        .swiss-reg-vermilion {{ background-color: {t['accent_vermilion']}; }}
        .swiss-reg-ochre {{ background-color: {t['accent_ochre']}; }}
        .swiss-reg-cobalt {{ background-color: {t['accent_cobalt']}; }}

        .swiss-masthead {{
            display: grid;
            grid-template-columns: 1.7fr 1fr;
            gap: 1.5rem;
            align-items: end;
            padding-bottom: 1.1rem;
            border-bottom: 2px solid {t['border_strong']};
        }}

        .swiss-kicker {{
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.74rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.16em;
            color: {t['text_cobalt']};
            margin-bottom: 0.25rem;
        }}

        .swiss-title {{
            font-family: 'Space Grotesk', sans-serif;
            font-size: clamp(2rem, 3.2vw, 2.7rem);
            font-weight: 700;
            letter-spacing: -0.04em;
            line-height: 0.98;
            color: {t['ink']};
            margin: 0;
        }}

        .swiss-subtitle {{
            font-size: 0.94rem;
            font-weight: 500;
            color: {t['muted']};
            margin-top: 0.35rem;
        }}

        .swiss-meta-grid {{
            display: grid;
            grid-template-columns: repeat(2, minmax(0, 1fr));
            gap: 0.45rem 1rem;
            border-left: 2px solid {t['border_strong']};
            padding-left: 1rem;
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.78rem;
        }}

        .meta-label {{
            color: {t['muted']};
            text-transform: uppercase;
            letter-spacing: 0.08em;
            display: block;
            font-size: 0.68rem;
            font-weight: 600;
        }}

        .meta-val {{
            color: {t['ink']};
            font-weight: 600;
        }}

        /* Architectural KPI Cells */
        .kpi-cell {{
            background-color: {t['surface']};
            border: 1px solid {t['border']};
            border-top: 2px solid {t['border_strong']};
            border-radius: 2px;
            padding: 0.8rem 0.9rem;
            height: 100%;
        }}

        .kpi-cell-muted {{
            background-color: {t['surface_alt']};
            border: 1px solid {t['border']};
            border-top: 2px solid {t['border_strong']};
            border-radius: 2px;
            padding: 0.75rem 0.9rem;
            height: 100%;
        }}

        .kpi-accent-vermilion {{
            border-top: 3px solid {t['accent_vermilion']} !important;
        }}

        .kpi-accent-amber {{
            border-top: 3px solid {t['accent_ochre']} !important;
        }}

        .kpi-accent-mint {{
            border-top: 3px solid {t['accent_emerald']} !important;
        }}

        .kpi-accent-cobalt {{
            border-top: 3px solid {t['accent_cobalt']} !important;
        }}

        .kpi-top {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 0.38rem;
        }}

        .kpi-label {{
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.70rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.09em;
            color: {t['muted']};
        }}

        .kpi-index {{
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.64rem;
            font-weight: 600;
            background-color: {t['tag_bg']};
            color: {t['tag_fg']};
            padding: 1px 5px;
            border-radius: 1px;
        }}

        .kpi-value {{
            font-family: 'JetBrains Mono', monospace;
            font-size: clamp(1.0rem, 1.32vw, 1.35rem);
            font-weight: 600;
            color: {t['ink']};
            line-height: 1.15;
            letter-spacing: -0.02em;
            white-space: nowrap;
            font-variant-numeric: tabular-nums;
            margin-bottom: 0.25rem;
        }}

        .kpi-value-sm {{
            font-family: 'JetBrains Mono', monospace;
            font-size: clamp(0.95rem, 1.18vw, 1.18rem);
            font-weight: 600;
            color: {t['ink']};
            line-height: 1.18;
            white-space: nowrap;
            font-variant-numeric: tabular-nums;
            margin-bottom: 0.18rem;
        }}

        .kpi-sub {{
            font-size: 0.80rem;
            font-weight: 500;
            color: {t['muted']};
            font-variant-numeric: tabular-nums;
        }}

        .tone-vermilion {{ color: {t['text_vermilion']}; font-weight: 600; }}
        .tone-amber {{ color: {t['text_ochre']}; font-weight: 600; }}
        .tone-mint {{ color: {t['text_emerald']}; font-weight: 600; }}
        .tone-cobalt {{ color: {t['text_cobalt']}; font-weight: 600; }}

        /* Section Headings & Chart Titles */
        .section-heading {{
            font-family: 'Space Grotesk', sans-serif;
            font-size: 1.18rem;
            font-weight: 700;
            letter-spacing: -0.02em;
            color: {t['ink']};
            margin: 0.35rem 0 0.2rem 0;
        }}

        .section-note {{
            font-size: 0.86rem;
            font-weight: 500;
            color: {t['muted']};
            margin-bottom: 0.95rem;
        }}

        .chart-label {{
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.76rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.08em;
            color: {t['ink']};
            border-bottom: 1px solid {t['border']};
            padding-bottom: 0.35rem;
            margin: 0.45rem 0 0.25rem 0;
        }}

        /* Tabs */
        div[data-baseweb="tab-list"] {{
            gap: 1.6rem;
            border-bottom: 1px solid {t['border']};
            margin-bottom: 1.15rem;
        }}

        [data-baseweb="tab-border"] {{
            background-color: {t['border']} !important;
        }}

        [data-baseweb="tab-highlight"] {{
            background-color: {t['accent_vermilion']} !important;
            height: 3px !important;
        }}

        button[data-baseweb="tab"],
        button[data-baseweb="tab"] * {{
            font-family: 'JetBrains Mono', monospace !important;
            font-size: 0.82rem !important;
            font-weight: 600 !important;
            text-transform: uppercase !important;
            letter-spacing: 0.07em !important;
            color: {t['muted']} !important;
        }}

        button[data-baseweb="tab"] {{
            padding: 0.65rem 0.1rem;
        }}

        button[data-baseweb="tab"]:hover,
        button[data-baseweb="tab"]:hover *,
        button[data-baseweb="tab"]:focus,
        button[data-baseweb="tab"]:focus *,
        button[data-baseweb="tab"][aria-selected="true"],
        button[data-baseweb="tab"][aria-selected="true"] * {{
            color: {t['ink']} !important;
            font-weight: 700 !important;
            background-color: transparent !important;
        }}

        /* Labels, Sliders & Alerts */
        .stSlider label,
        .stRadio label,
        .stMultiSelect label,
        [data-testid="stWidgetLabel"] p {{
            color: {t['ink']} !important;
            font-weight: 600 !important;
        }}

        [data-testid="stSlider"] [role="slider"] {{
            background-color: {t['accent_vermilion']} !important;
            border: 2px solid {t['bg']} !important;
            box-shadow: 0 0 0 1px {t['border_strong']} !important;
        }}

        [data-testid="stSliderThumbValue"],
        .stSlider p,
        .stSlider span {{
            color: {t['ink']} !important;
            font-weight: 600 !important;
        }}

        [data-testid="stTickBarMin"],
        [data-testid="stTickBarMax"] {{
            color: {t['muted']} !important;
            font-weight: 600 !important;
        }}

        [data-testid="stAlert"] {{
            background-color: {t['surface']} !important;
            border: 1px solid {t['border']} !important;
            border-left: 4px solid {t['accent_ochre']} !important;
            border-radius: 2px !important;
            color: {t['ink']} !important;
        }}

        [data-testid="stAlert"] p,
        [data-testid="stAlert"] svg {{
            color: {t['ink']} !important;
            fill: {t['ink']} !important;
        }}

        [data-testid="stDataFrame"] {{
            border: 1.5px solid {t['border_strong']};
            border-radius: 2px;
            font-variant-numeric: tabular-nums;
        }}

        @media (max-width: 900px) {{
            .swiss-masthead {{
                grid-template-columns: 1fr;
            }}
            .swiss-meta-grid {{
                border-left: none;
                border-top: 1px solid {t['border']};
                padding-left: 0;
                padding-top: 0.65rem;
            }}
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_cell(
    index: str,
    label: str,
    value: str,
    subtext: str,
    accent: str = "none",
    sub_tone: str = "neutral",
    muted: bool = False,
) -> None:
    cls = "kpi-cell-muted" if muted else "kpi-cell"
    if accent in {"vermilion", "amber", "mint", "cobalt"}:
        cls += f" kpi-accent-{accent}"
    val_cls = "kpi-value-sm" if muted else "kpi-value"
    sub_cls = "kpi-sub"
    if sub_tone in {"vermilion", "amber", "mint", "cobalt"}:
        sub_cls += f" tone-{sub_tone}"

    st.markdown(
        f"""
        <div class="{cls}">
            <div class="kpi-top">
                <span class="kpi-label">{html.escape(label)}</span>
                <span class="kpi-index">{html.escape(index)}</span>
            </div>
            <div class="{val_cls}">{html.escape(value)}</div>
            <div class="{sub_cls}">{html.escape(subtext)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def ensure_database_bootstrapped() -> None:
    if database_has_data(DEFAULT_DB_PATH):
        return

    with st.spinner("Building retail dataset and SQLite database..."):
        required = ("products.csv", "sales.csv", "inventory.csv")
        csvs_ready = all((DEFAULT_DATA_DIR / name).exists() for name in required)
        if csvs_ready:
            p_head = pd.read_csv(DEFAULT_DATA_DIR / "products.csv", nrows=1)
            s_head = pd.read_csv(DEFAULT_DATA_DIR / "sales.csv", nrows=1)
            if "price_tier" not in p_head.columns or "date" not in s_head.columns:
                csvs_ready = False

        if not csvs_ready:
            generate_mock_data(output_dir=DEFAULT_DATA_DIR, num_skus=150, days=90, seed=42)
        ingest_from_csv(data_dir=DEFAULT_DATA_DIR, db_path=DEFAULT_DB_PATH)


@st.cache_data(show_spinner=False)
def load_filter_options() -> dict[str, list[str]]:
    return get_filter_options(db_path=DEFAULT_DB_PATH)


@st.cache_data(show_spinner=False)
def load_sku_metrics(
    categories: tuple[str, ...],
    seasons: tuple[str, ...],
    price_tiers: tuple[str, ...],
) -> pd.DataFrame:
    return get_sku_metrics(
        db_path=DEFAULT_DB_PATH,
        categories=list(categories),
        seasons=list(seasons),
        price_tiers=list(price_tiers),
    )


DEFAULT_USD_TO_INR = 85.0


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_usd_to_inr_rate() -> tuple[float, bool]:
    """Fetch the live USD -> INR rate, falling back to DEFAULT_USD_TO_INR offline."""
    endpoints = [
        ("https://api.frankfurter.app/latest?from=USD&to=INR", ("rates", "INR")),
        ("https://open.er-api.com/v6/latest/USD", ("rates", "INR")),
    ]
    for url, path in endpoints:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "SELVEDGE/1.0"})
            with urllib.request.urlopen(req, timeout=4) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            val = payload
            for key in path:
                val = val[key]
            rate = float(val)
            if 10.0 <= rate <= 500.0:
                return round(rate, 2), True
        except Exception:
            continue
    return DEFAULT_USD_TO_INR, False


def format_inr_commas(value: float) -> str:
    sign = "-" if value < 0 else ""
    s = str(int(round(abs(value))))
    if len(s) <= 3:
        return f"{sign}₹{s}"
    last3, rest = s[-3:], s[:-3]
    parts = []
    while len(rest) > 2:
        parts.append(rest[-2:])
        rest = rest[:-2]
    if rest:
        parts.append(rest)
    return f"{sign}₹{','.join(reversed(parts))},{last3}"


def format_money(usd_value: float, currency: str, fx_rate: float) -> str:
    amount = float(usd_value) * (fx_rate if currency == "INR" else 1.0)
    if currency == "USD":
        return f"${amount:,.0f}"
    abs_val = abs(amount)
    sign = "-" if amount < 0 else ""
    if abs_val >= 1e7:
        return f"{sign}₹{abs_val / 1e7:.2f} Cr"
    if abs_val >= 1e5:
        return f"{sign}₹{abs_val / 1e5:.2f} L"
    return format_inr_commas(amount)


def scale_money_cols(df: pd.DataFrame, cols: list[str], factor: float) -> pd.DataFrame:
    out = df.copy()
    if factor != 1.0:
        for col in cols:
            if col in out.columns:
                out[col] = (out[col].astype(float) * factor).round(2)
    return out


def render_sidebar(
    options: dict[str, list[str]],
) -> tuple[str, str, list[str], list[str], list[str]]:
    with st.sidebar:
        st.markdown("**APPEARANCE**")
        theme_name = st.radio(
            "Theme",
            options=["Light", "Dark"],
            horizontal=True,
            label_visibility="collapsed",
        )

        st.markdown("**CURRENCY**")
        currency_label = st.radio(
            "Currency",
            options=["INR (₹)", "USD ($)"],
            horizontal=True,
            label_visibility="collapsed",
        )
        currency = "INR" if currency_label.startswith("INR") else "USD"

        st.divider()
        st.markdown("**ASSORTMENT FILTERS**")

        cats = options.get("categories", [])
        seasons = options.get("seasons", [])
        tiers = options.get("price_tiers", [])

        selected_cats = st.multiselect("Category", options=cats, default=cats)
        selected_seasons = st.multiselect("Season", options=seasons, default=seasons)
        selected_tiers = st.multiselect("Price Tier", options=tiers, default=tiers)

        st.divider()
        st.markdown("**DATA PIPELINE**")

        if st.button("Regenerate 90-Day Demo Data", width="stretch"):
            seed = int(time.time()) % 1_000_000
            with st.spinner("Generating 90-day POS data and reloading SQLite..."):
                generate_mock_data(output_dir=DEFAULT_DATA_DIR, num_skus=150, days=90, seed=seed)
                res = ingest_from_csv(data_dir=DEFAULT_DATA_DIR, db_path=DEFAULT_DB_PATH)
            st.cache_data.clear()
            st.session_state["flash_message"] = (
                f"Demo data refreshed (seed {seed}): {res['products_loaded']} SKUs, "
                f"{res['sales_loaded']:,} sales rows."
            )
            st.rerun()

        with st.expander("Upload Custom CSVs"):
            st.caption(
                "`products.csv`, `sales.csv`, `inventory.csv` — see README.md for required columns."
            )
            p_file = st.file_uploader("products.csv", type=["csv"], key="up_products")
            s_file = st.file_uploader("sales.csv", type=["csv"], key="up_sales")
            i_file = st.file_uploader("inventory.csv", type=["csv"], key="up_inventory")

            if st.button("Load Uploaded CSVs", width="stretch"):
                if not (p_file and s_file and i_file):
                    st.error("Upload all three files: products.csv, sales.csv, and inventory.csv.")
                else:
                    try:
                        p_df = pd.read_csv(p_file, dtype={"sku_id": str}, encoding="utf-8-sig")
                        s_df = pd.read_csv(s_file, dtype={"sku_id": str}, encoding="utf-8-sig")
                        i_df = pd.read_csv(i_file, dtype={"sku_id": str}, encoding="utf-8-sig")
                        res = ingest_dataframes(p_df, s_df, i_df, db_path=DEFAULT_DB_PATH)
                        st.cache_data.clear()
                        st.session_state["flash_message"] = (
                            f"Loaded {res['products_loaded']} SKUs and {res['sales_loaded']:,} sales rows."
                        )
                        st.rerun()
                    except (
                        ValueError,
                        pd.errors.EmptyDataError,
                        pd.errors.ParserError,
                        UnicodeDecodeError,
                    ) as exc:
                        st.error(f"CSV validation error: {exc}")

    return theme_name, currency, selected_cats, selected_seasons, selected_tiers


def style_swiss_chart(fig: go.Figure, t: dict[str, str]) -> go.Figure:
    fig.update_layout(
        title_text="",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="JetBrains Mono, Inter, sans-serif", size=12, color=t["ink"]),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0.0,
            title_text="",
            font=dict(color=t["ink"], size=12),
        ),
        hoverlabel=dict(
            bgcolor=t["surface"],
            bordercolor=t["border_strong"],
            font=dict(color=t["ink"], family="JetBrains Mono, monospace", size=12),
        ),
        margin=dict(t=44, b=40, l=56, r=20),
    )
    fig.update_xaxes(
        showgrid=False,
        linecolor=t["border"],
        tickfont=dict(color=t["muted"], size=11),
        title_font=dict(color=t["muted"], size=12),
        automargin=True,
        title_standoff=10,
    )
    fig.update_yaxes(
        showgrid=True,
        gridcolor=t["grid"],
        zeroline=False,
        linecolor=t["border"],
        tickfont=dict(color=t["muted"], size=11),
        title_font=dict(color=t["muted"], size=12),
        automargin=True,
        title_standoff=12,
    )
    return fig


def render_kpi_strip(kpis: dict[str, float | int], currency: str, fx_rate: float) -> None:
    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        render_kpi_cell(
            "01",
            "Total Revenue",
            format_money(kpis["total_revenue"], currency, fx_rate),
            f"{kpis['total_units_sold']:,} units sold",
        )
    with c2:
        render_kpi_cell("02", "Gross Margin", f"{kpis['overall_gross_margin_pct']:.1f}%", f"GMROI {kpis['overall_gmroi']:.2f}x")
    with c3:
        render_kpi_cell("03", "Sell-Through", f"{kpis['portfolio_sell_through_pct']:.1f}%", f"{kpis['total_skus']} active SKUs")
    with c4:
        render_kpi_cell(
            "04",
            "At-Risk Stockout",
            format_money(kpis["at_risk_stockout_revenue"], currency, fx_rate),
            f"{kpis['urgent_reorder_count']} urgent reorders",
            accent="vermilion",
            sub_tone="vermilion" if kpis["urgent_reorder_count"] > 0 else "neutral",
        )
    with c5:
        render_kpi_cell(
            "05",
            "Dead Stock Capital",
            format_money(kpis["trapped_dead_stock_capital"], currency, fx_rate),
            f"{kpis['markdown_candidate_count']} slow-movers",
            accent="amber",
            sub_tone="amber" if kpis["markdown_candidate_count"] > 0 else "neutral",
        )


def render_stockout_tab(sku_df: pd.DataFrame, currency: str, fx_rate: float) -> None:
    factor = fx_rate if currency == "INR" else 1.0
    col_fmt = "₹%.2f" if currency == "INR" else "dollar"

    st.markdown('<div class="section-heading">01 / Urgent Reorder Queue</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="section-note">'
        "SKUs where Sell-Through &gt; 65% and Weeks of Supply &lt; Vendor Lead Time. "
        "Suggested PO quantities cover 6 weeks of demand net of on-hand and on-order units."
        "</div>",
        unsafe_allow_html=True,
    )

    urgent = (
        sku_df[sku_df["buyer_alert"] == "URGENT REORDER"]
        .sort_values(["wos", "estimated_lost_revenue"], ascending=[True, False])
        .reset_index(drop=True)
    )

    if urgent.empty:
        st.info("No urgent stockout risks for the current filter selection.")
        return

    c1, c2, c3, c4, c5 = st.columns([1, 1, 1, 1, 1.3])
    with c1:
        render_kpi_cell("R1", "Urgent SKUs", f"{len(urgent)}", "Below lead-time cover", muted=True)
    with c2:
        render_kpi_cell(
            "R2",
            "At-Risk Revenue",
            format_money(float(urgent["estimated_lost_revenue"].sum()), currency, fx_rate),
            "If delayed",
            accent="vermilion",
            sub_tone="vermilion",
            muted=True,
        )
    with c3:
        render_kpi_cell("R3", "Reorder Units", f"{int(urgent['suggested_reorder_qty'].sum()):,}", "6-week demand target", muted=True)
    with c4:
        render_kpi_cell(
            "R4",
            "Est. PO Cost",
            format_money(float(urgent["estimated_po_cost"].sum()), currency, fx_rate),
            "Wholesale cost",
            muted=True,
        )

    export_cols = [
        "sku_id", "style_name", "category", "price_tier", "season",
        "cost_price", "retail_price", "on_hand_qty", "on_order_qty",
        "avg_weekly_units", "sell_through_pct", "wos", "lead_time_days",
        "suggested_reorder_qty", "estimated_po_cost", "estimated_lost_revenue",
    ]
    urgent_disp = scale_money_cols(
        urgent,
        ["cost_price", "retail_price", "estimated_po_cost", "estimated_lost_revenue"],
        factor,
    )
    export_df = urgent_disp[export_cols].copy()
    export_df.insert(5, "currency", currency)

    with c5:
        st.markdown("<div style='height: 1.25rem;'></div>", unsafe_allow_html=True)
        st.download_button(
            label=f"Export Reorder PO ({currency} .csv)",
            data=export_df.to_csv(index=False).encode("utf-8"),
            file_name=f"selvedge_reorder_po_{currency}_{date.today().isoformat()}.csv",
            mime="text/csv",
            type="primary",
            width="stretch",
        )

    st.markdown("<div style='height: 0.7rem;'></div>", unsafe_allow_html=True)
    table_cols = [
        "sku_id", "style_name", "category", "price_tier",
        "sell_through_pct", "wos", "lead_time_days", "on_hand_qty",
        "on_order_qty", "suggested_reorder_qty", "estimated_po_cost", "estimated_lost_revenue",
    ]
    st.dataframe(
        urgent_disp[table_cols],
        hide_index=True,
        width="stretch",
        column_config={
            "sku_id": "SKU",
            "style_name": "Style Name",
            "category": "Category",
            "price_tier": "Tier",
            "sell_through_pct": st.column_config.NumberColumn("Sell-Through", format="%.1f%%"),
            "wos": st.column_config.NumberColumn("WOS", format="%.1f"),
            "lead_time_days": st.column_config.NumberColumn("Lead Time (d)", format="%d"),
            "on_hand_qty": st.column_config.NumberColumn("On Hand", format="%d"),
            "on_order_qty": st.column_config.NumberColumn("On Order", format="%d"),
            "suggested_reorder_qty": st.column_config.NumberColumn("Reorder Qty", format="%d"),
            "estimated_po_cost": st.column_config.NumberColumn("Est. PO Cost", format=col_fmt),
            "estimated_lost_revenue": st.column_config.NumberColumn("At-Risk Rev", format=col_fmt),
        },
    )


def render_markdown_tab(sku_df: pd.DataFrame, t: dict[str, str], currency: str, fx_rate: float) -> None:
    factor = fx_rate if currency == "INR" else 1.0
    col_fmt = "₹%.2f" if currency == "INR" else "dollar"
    axis_unit = "INR (₹)" if currency == "INR" else "USD ($)"

    st.markdown('<div class="section-heading">02 / Dead Stock & Clearance Simulator</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="section-note">'
        "Aging SKUs with Sell-Through &lt; 25% and Days on Floor &gt; 28. "
        "Model markdown depth and velocity lift before committing to blanket discounts."
        "</div>",
        unsafe_allow_html=True,
    )

    markdown_df = (
        sku_df[sku_df["buyer_alert"] == "MARKDOWN CANDIDATE"]
        .sort_values("dead_stock_value", ascending=False)
        .reset_index(drop=True)
    )

    if markdown_df.empty:
        st.info("No aging markdown candidates for the current filter selection.")
        return

    s1, s2 = st.columns(2)
    with s1:
        discount_pct = st.slider("Discount Depth (% Off Retail)", 10, 60, 30, 5, format="%d%%")
    with s2:
        lift_pct = st.slider("Projected Clearance Lift (% Velocity Gain)", 0, 250, 100, 10, format="+%d%%")

    sim_df, summary = simulate_markdown(markdown_df, float(discount_pct), float(lift_pct))
    gm_delta = summary["post_markdown_weighted_gm_pct"] - summary["original_weighted_gm_pct"]

    m1, m2, m3, m4 = st.columns(4)
    with m1:
        render_kpi_cell(
            "M1",
            "Trapped Capital",
            format_money(summary["current_trapped_capital"], currency, fx_rate),
            f"{summary['total_on_hand_units']:,} slow units at cost",
            accent="amber",
            sub_tone="amber",
            muted=True,
        )
    with m2:
        render_kpi_cell(
            "M2",
            "Recovered Cash",
            format_money(summary["recovered_cash"], currency, fx_rate),
            f"{summary['total_cleared_units']:,} projected units cleared",
            accent="mint",
            sub_tone="mint",
            muted=True,
        )
    with m3:
        render_kpi_cell(
            "M3",
            "Remaining Trapped",
            format_money(summary["remaining_trapped_capital"], currency, fx_rate),
            f"Cost freed: {format_money(summary['capital_freed_cost'], currency, fx_rate)}",
            muted=True,
        )
    with m4:
        render_kpi_cell(
            "M4",
            "Post-Markdown GM",
            f"{summary['post_markdown_weighted_gm_pct']:.1f}%",
            f"{gm_delta:+.1f} pts vs. {summary['original_weighted_gm_pct']:.1f}% full-price",
            sub_tone="vermilion" if summary["post_markdown_weighted_gm_pct"] < 0 else "neutral",
            muted=True,
        )

    if summary["below_cost_sku_count"] > 0:
        st.warning(
            f"At {discount_pct}% off, {summary['below_cost_sku_count']} SKU(s) price below wholesale cost."
        )

    st.markdown('<div class="chart-label">Working Capital Recovery</div>', unsafe_allow_html=True)
    raw_amounts = [
        summary["current_trapped_capital"],
        summary["recovered_cash"],
        summary["remaining_trapped_capital"],
    ]
    cap_df = pd.DataFrame(
        {
            "Bucket": ["Current Trapped Capital", "Projected Recovered Cash", "Remaining Trapped Capital"],
            "Amount": [round(v * factor, 2) for v in raw_amounts],
            "Label": [format_money(v, currency, fx_rate) for v in raw_amounts],
        }
    )
    fig_cap = px.bar(
        cap_df,
        x="Amount",
        y="Bucket",
        orientation="h",
        color="Bucket",
        text="Label",
        color_discrete_map={
            "Current Trapped Capital": t["accent_ochre"],
            "Projected Recovered Cash": t["accent_emerald"],
            "Remaining Trapped Capital": t["neutral_bar"],
        },
    )
    fig_cap.update_traces(showlegend=False, textposition="outside", textfont=dict(color=t["ink"], size=12))
    style_swiss_chart(fig_cap, t)
    max_amt = float(cap_df["Amount"].max()) if not cap_df.empty else 0.0
    fig_cap.update_layout(
        height=220,
        margin=dict(t=14, b=28, l=20, r=76),
        xaxis_title=axis_unit,
        yaxis_title="",
        xaxis_range=[0, max(100.0, max_amt * 1.22)],
    )
    fig_cap.update_yaxes(automargin=True)
    st.plotly_chart(fig_cap, width="stretch", theme=None)

    md_cols = [
        "sku_id", "style_name", "category", "price_tier", "days_on_floor",
        "on_hand_qty", "sell_through_pct", "dead_stock_value", "retail_price",
        "discounted_price", "projected_cleared_units", "recovered_cash", "post_markdown_gm_pct",
    ]
    sim_disp = scale_money_cols(
        sim_df,
        ["dead_stock_value", "retail_price", "discounted_price", "recovered_cash"],
        factor,
    )
    st.dataframe(
        sim_disp[md_cols],
        hide_index=True,
        width="stretch",
        column_config={
            "sku_id": "SKU",
            "style_name": "Style Name",
            "category": "Category",
            "price_tier": "Tier",
            "days_on_floor": st.column_config.NumberColumn("Days on Floor", format="%d"),
            "on_hand_qty": st.column_config.NumberColumn("On Hand", format="%d"),
            "sell_through_pct": st.column_config.NumberColumn("Sell-Through", format="%.1f%%"),
            "dead_stock_value": st.column_config.NumberColumn("Trapped Capital", format=col_fmt),
            "retail_price": st.column_config.NumberColumn("Orig. Retail", format=col_fmt),
            "discounted_price": st.column_config.NumberColumn("Promo Price", format=col_fmt),
            "projected_cleared_units": st.column_config.NumberColumn("Cleared Units", format="%d"),
            "recovered_cash": st.column_config.NumberColumn("Recovered Cash", format=col_fmt),
            "post_markdown_gm_pct": st.column_config.NumberColumn("Post-MD GM", format="%.1f%%"),
        },
    )

    md_export = sim_disp[md_cols].copy()
    md_export.insert(4, "currency", currency)
    st.download_button(
        label=f"Export Markdown Plan ({discount_pct}% Off / +{lift_pct}% Lift · {currency} .csv)",
        data=md_export.to_csv(index=False).encode("utf-8"),
        file_name=f"selvedge_markdown_plan_{discount_pct}pct_{currency}_{date.today().isoformat()}.csv",
        mime="text/csv",
    )


def render_assortment_tab(sku_df: pd.DataFrame, t: dict[str, str], currency: str, fx_rate: float) -> None:
    factor = fx_rate if currency == "INR" else 1.0
    col_fmt = "₹%.2f" if currency == "INR" else "dollar"

    st.markdown('<div class="section-heading">03 / Assortment & GMROI Matrix</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="chart-label">Sell-Through Rate (%) vs. GMROI — Sized by Revenue</div>',
        unsafe_allow_html=True,
    )

    scatter = sku_df.copy()
    scatter["bubble_size"] = np.maximum(scatter["revenue"], 200.0)
    scatter["revenue_label"] = scatter["revenue"].map(lambda v: format_money(v, currency, fx_rate))
    scatter["wos_display"] = scatter["wos"].apply(lambda v: "N/A (0 sales)" if pd.isna(v) else f"{v:.1f} wks")

    cat_palette = [
        t["ink"],
        t["accent_cobalt"],
        t["accent_emerald"],
        t["accent_vermilion"],
        t["accent_ochre"],
    ]
    fig_quad = px.scatter(
        scatter,
        x="sell_through_pct",
        y="gmroi",
        size="bubble_size",
        size_max=28,
        color="category",
        color_discrete_sequence=cat_palette,
        hover_name="style_name",
        labels={"revenue_label": f"Revenue ({currency})", "wos_display": "WOS"},
        hover_data={
            "sku_id": True,
            "price_tier": True,
            "assortment_quadrant": True,
            "revenue_label": True,
            "gross_margin_pct": ":.1f",
            "wos_display": True,
            "bubble_size": False,
        },
    )
    fig_quad.update_traces(marker=dict(opacity=0.86, line=dict(width=1.2, color=t["bg"])))
    fig_quad.add_vline(x=QUADRANT_STR_BENCHMARK, line_dash="dot", line_color=t["crosshair"])
    fig_quad.add_hline(y=QUADRANT_GMROI_BENCHMARK, line_dash="dot", line_color=t["crosshair"])

    max_y = max(3.2, float(scatter["gmroi"].max()) * 1.15)
    min_y = min(-0.35, float(scatter["gmroi"].min()) - 0.35)

    for qx, qy, qlabel, qcol in (
        (98, max_y * 0.94, "<b>STARS · HIGH STR / HIGH GMROI</b>", t["text_emerald"]),
        (2, max_y * 0.94, "<b>CASH COWS · LOW STR / HIGH GMROI</b>", t["text_cobalt"]),
        (98, min_y + 0.14, "<b>TRAFFIC DRIVERS · HIGH STR / LOW GMROI</b>", t["text_ochre"]),
        (2, min_y + 0.14, "<b>CAPITAL TRAPS · LOW STR / LOW GMROI</b>", t["text_vermilion"]),
    ):
        fig_quad.add_annotation(
            x=qx,
            y=qy,
            text=qlabel,
            showarrow=False,
            xanchor="right" if qx > 50 else "left",
            font=dict(family="JetBrains Mono, monospace", size=11, color=qcol),
        )

    style_swiss_chart(fig_quad, t)
    fig_quad.update_layout(
        height=440,
        xaxis_title="Sell-Through Rate (%)",
        yaxis_title="GMROI",
        xaxis_range=[-3, 104],
        yaxis_range=[min_y, max_y],
    )
    st.plotly_chart(fig_quad, width="stretch", theme=None)

    tier_summary = get_price_tier_summary(sku_df)
    cat_summary = get_category_summary(sku_df)

    col_left, col_right = st.columns(2)
    for container, df_grp, x_col, heading, x_title in (
        (col_left, tier_summary, "price_tier", "Price Tier Comparison", "Price Tier"),
        (col_right, cat_summary, "category", "Category Comparison", "Category"),
    ):
        with container:
            st.markdown(f'<div class="chart-label">{heading}</div>', unsafe_allow_html=True)
            melted = df_grp.melt(
                id_vars=[x_col],
                value_vars=["sell_through_pct", "gross_margin_pct"],
                var_name="Metric",
                value_name="Percent",
            )
            melted["Metric"] = melted["Metric"].map(
                {"sell_through_pct": "Sell-Through %", "gross_margin_pct": "Gross Margin %"}
            )
            fig_bar = px.bar(
                melted,
                x=x_col,
                y="Percent",
                color="Metric",
                barmode="group",
                text_auto=".1f",
                color_discrete_map={"Sell-Through %": t["bar_primary"], "Gross Margin %": t["accent_emerald"]},
            )
            fig_bar.update_traces(marker_line_width=0, textposition="outside", textfont=dict(color=t["ink"], size=11))
            style_swiss_chart(fig_bar, t)
            top_val = float(melted["Percent"].max()) if not melted.empty else 0.0
            fig_bar.update_layout(
                xaxis_title=x_title,
                yaxis_title="Percent (%)",
                yaxis_range=[0, max(100.0, top_val + 14.0)],
            )
            st.plotly_chart(fig_bar, width="stretch", theme=None)

    st.markdown('<div class="chart-label">Category Performance Scorecard</div>', unsafe_allow_html=True)
    score_cols = [
        "category", "sku_count", "units_sold", "on_hand_qty", "revenue",
        "sell_through_pct", "gross_margin_pct", "gmroi", "avg_wos",
        "urgent_reorder_count", "markdown_candidate_count",
        "estimated_lost_revenue", "dead_stock_value",
    ]
    cat_disp = scale_money_cols(
        cat_summary,
        ["revenue", "estimated_lost_revenue", "dead_stock_value"],
        factor,
    )
    st.dataframe(
        cat_disp[score_cols],
        hide_index=True,
        width="stretch",
        column_config={
            "category": "Category",
            "sku_count": st.column_config.NumberColumn("SKUs", format="%d"),
            "units_sold": st.column_config.NumberColumn("Units Sold", format="%d"),
            "on_hand_qty": st.column_config.NumberColumn("On Hand", format="%d"),
            "revenue": st.column_config.NumberColumn("Revenue", format=col_fmt),
            "sell_through_pct": st.column_config.NumberColumn("Sell-Through", format="%.1f%%"),
            "gross_margin_pct": st.column_config.NumberColumn("Gross Margin", format="%.1f%%"),
            "gmroi": st.column_config.NumberColumn("GMROI", format="%.2fx"),
            "avg_wos": st.column_config.NumberColumn("Avg WOS", format="%.1f"),
            "urgent_reorder_count": st.column_config.NumberColumn("Urgent SKUs", format="%d"),
            "markdown_candidate_count": st.column_config.NumberColumn("Markdown SKUs", format="%d"),
            "estimated_lost_revenue": st.column_config.NumberColumn("At-Risk Rev", format=col_fmt),
            "dead_stock_value": st.column_config.NumberColumn("Trapped Capital", format=col_fmt),
        },
    )


def main() -> None:
    ensure_database_bootstrapped()
    options = load_filter_options()
    theme_name, currency, selected_cats, selected_seasons, selected_tiers = render_sidebar(options)
    fx_rate, is_live_fx = fetch_usd_to_inr_rate() if currency == "INR" else (DEFAULT_USD_TO_INR, False)

    theme = THEMES[theme_name]
    inject_swiss_styles(theme)

    if "flash_message" in st.session_state:
        st.success(st.session_state.pop("flash_message"))

    cat_txt = "ALL" if len(selected_cats) == len(options.get("categories", [])) else ", ".join(selected_cats) or "NONE"
    sea_txt = "ALL" if len(selected_seasons) == len(options.get("seasons", [])) else ", ".join(selected_seasons) or "NONE"
    tier_txt = "ALL" if len(selected_tiers) == len(options.get("price_tiers", [])) else ", ".join(selected_tiers) or "NONE"
    curr_txt = f"INR (₹ · {fx_rate:.2f}/USD · {'LIVE' if is_live_fx else 'EST'})" if currency == "INR" else "USD ($)"

    if not selected_cats or not selected_seasons or not selected_tiers:
        st.markdown(
            f"""
            <div class="swiss-masthead-wrap">
                <div class="swiss-reg-bar">
                    <div class="swiss-reg-ink"></div>
                    <div class="swiss-reg-vermilion"></div>
                    <div class="swiss-reg-ochre"></div>
                    <div class="swiss-reg-cobalt"></div>
                </div>
                <div class="swiss-masthead">
                    <div>
                        <div class="swiss-kicker">00 / Fashion Buying Workbench</div>
                        <h1 class="swiss-title">SELVEDGE</h1>
                        <div class="swiss-subtitle">Retail Sales &amp; Inventory Intelligence</div>
                    </div>
                    <div class="swiss-meta-grid">
                        <div><span class="meta-label">Window</span><span class="meta-val">90D POS</span></div>
                        <div><span class="meta-label">Currency</span><span class="meta-val">{html.escape(curr_txt)}</span></div>
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.info("Select at least one Category, Season, and Price Tier in the sidebar.")
        return

    sku_df = load_sku_metrics(tuple(selected_cats), tuple(selected_seasons), tuple(selected_tiers))

    st.markdown(
        f"""
        <div class="swiss-masthead-wrap">
            <div class="swiss-reg-bar">
                <div class="swiss-reg-ink"></div>
                <div class="swiss-reg-vermilion"></div>
                <div class="swiss-reg-ochre"></div>
                <div class="swiss-reg-cobalt"></div>
            </div>
            <div class="swiss-masthead">
                <div>
                    <div class="swiss-kicker">00 / Fashion Buying Workbench</div>
                    <h1 class="swiss-title">SELVEDGE</h1>
                    <div class="swiss-subtitle">Retail Sales &amp; Inventory Intelligence</div>
                </div>
                <div class="swiss-meta-grid">
                    <div><span class="meta-label">Categories</span><span class="meta-val">{html.escape(cat_txt)}</span></div>
                    <div><span class="meta-label">Seasons</span><span class="meta-val">{html.escape(sea_txt)}</span></div>
                    <div><span class="meta-label">Currency</span><span class="meta-val">{html.escape(curr_txt)}</span></div>
                    <div><span class="meta-label">Assortment</span><span class="meta-val">{len(sku_df)} SKUs · {html.escape(tier_txt)}</span></div>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if sku_df.empty:
        st.warning("No SKUs match the selected filter combination.")
        return

    kpis = get_kpi_summary(sku_df)
    render_kpi_strip(kpis, currency, fx_rate)
    st.markdown("<div style='height: 0.75rem;'></div>", unsafe_allow_html=True)

    tab1, tab2, tab3 = st.tabs(
        [
            "01 / Stockout Prevention",
            "02 / Dead Stock & Markdown",
            "03 / Assortment & GMROI",
        ]
    )
    with tab1:
        render_stockout_tab(sku_df, currency, fx_rate)
    with tab2:
        render_markdown_tab(sku_df, theme, currency, fx_rate)
    with tab3:
        render_assortment_tab(sku_df, theme, currency, fx_rate)


if __name__ == "__main__":
    main()
