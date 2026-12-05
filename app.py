from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pandas as pd
import plotly.express as px
import streamlit as st


ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "deliverables" / "data"
WORK_DIR = ROOT / "work"

TIER_ORDER = ["CALL THIS WEEK", "CALL THIS MONTH", "MONITOR", "HEALTHY"]
TIER_COLORS = {
    "CALL THIS WEEK": "#c44536",
    "CALL THIS MONTH": "#e8953d",
    "MONITOR": "#d2ae45",
    "HEALTHY": "#36856b",
}

st.set_page_config(
    page_title="The Silent Fleet | Operations Dashboard",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    :root { color-scheme: light; }
    .stApp,
    [data-testid="stAppViewContainer"],
    [data-testid="stMain"],
    [data-testid="stMainBlockContainer"] {
        background: #f5f7fa !important;
        color: #142b45 !important;
    }
    [data-testid="stHeader"] { background: rgba(245, 247, 250, 0.96) !important; }
    [data-testid="stMain"] h1,
    [data-testid="stMain"] h2,
    [data-testid="stMain"] h3,
    [data-testid="stMain"] h4,
    [data-testid="stMain"] p,
    [data-testid="stMain"] label,
    [data-testid="stMain"] li,
    [data-testid="stMain"] [data-testid="stCaptionContainer"],
    [data-testid="stMain"] [data-testid="stWidgetLabel"] {
        color: #142b45 !important;
    }
    [data-testid="stMain"] [data-testid="stCaptionContainer"] {
        color: #475569 !important;
    }
    [data-testid="stMain"] [data-testid="stAlert"] {
        background: #ffffff !important;
        border: 1px solid #dbe3ec !important;
        color: #142b45 !important;
    }
    [data-testid="stMain"] [data-testid="stAlert"] *,
    [data-testid="stMain"] [data-testid="stAlert"] p {
        color: #142b45 !important;
    }
    [data-testid="stMain"] input,
    [data-testid="stMain"] textarea,
    [data-testid="stMain"] [data-baseweb="select"] > div {
        background: #ffffff !important;
        color: #142b45 !important;
    }
    [data-testid="stMain"] input,
    [data-testid="stMain"] textarea {
        -webkit-text-fill-color: #142b45 !important;
    }
    [data-testid="stSidebar"] {
        background: #10243a !important;
    }
    [data-testid="stSidebar"] * {
        color: #eef4fa !important;
    }
    [data-testid="stSidebar"] [data-testid="stWidgetLabel"],
    [data-testid="stSidebar"] [data-testid="stWidgetLabel"] *,
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {
        color: #eef4fa !important;
    }
    [data-testid="stSidebar"] [data-baseweb="select"] > div {
        background: #ffffff !important;
        color: #142b45 !important;
    }
    [data-testid="stSidebar"] [data-baseweb="select"] input,
    [data-testid="stSidebar"] [data-baseweb="select"] span {
        color: #142b45 !important;
        -webkit-text-fill-color: #142b45 !important;
    }
    [data-testid="stSidebar"] [data-baseweb="tag"] {
        background: #e8eef4 !important;
    }
    [data-testid="stSidebar"] [data-baseweb="tag"] *,
    [data-testid="stSidebar"] [data-baseweb="tag"] svg {
        color: #142b45 !important;
        fill: #142b45 !important;
    }
    [data-testid="stMetric"] {
        background: #ffffff !important;
        border: 1px solid #dbe3ec !important;
        padding: 16px;
        border-radius: 12px;
        box-shadow: 0 2px 8px rgba(16, 36, 58, 0.08);
    }
    [data-testid="stMetric"] [data-testid="stMetricLabel"],
    [data-testid="stMetric"] [data-testid="stMetricLabel"] *,
    [data-testid="stMetric"] [data-testid="stMetricLabel"] p {
        color: #475569 !important;
    }
    [data-testid="stMetric"] [data-testid="stMetricValue"],
    [data-testid="stMetric"] [data-testid="stMetricValue"] * {
        color: #142b45 !important;
        -webkit-text-fill-color: #142b45 !important;
    }
    [data-testid="stPlotlyChart"] {
        background: #ffffff !important;
        border: 1px solid #e4e9ef;
        border-radius: 12px;
    }
    .hero {
        background: linear-gradient(110deg, #10243a 0%, #1c4961 100%);
        padding: 25px 30px; border-radius: 16px; color: white; margin-bottom: 20px;
    }
    [data-testid="stMain"] .hero h1 {
        margin: 0 0 5px 0;
        font-size: 2rem;
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
    }
    [data-testid="stMain"] .hero p {
        margin: 0;
        color: #E2E8F0 !important;
        -webkit-text-fill-color: #E2E8F0 !important;
    }
    .small-note { color: #5b6876; font-size: 0.9rem; }
    .best-match-badge {
        display: inline-block;
        background: #e7f4ec;
        color: #23633c !important;
        border: 1px solid #b8dfc7;
        border-radius: 999px;
        padding: 3px 10px;
        font-size: 0.78rem;
        font-weight: 700;
        letter-spacing: 0.04em;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def style_chart(chart: Any) -> Any:
    chart.update_layout(
        template="plotly_white",
        paper_bgcolor="#ffffff",
        plot_bgcolor="#ffffff",
        font={"family": "Inter, Arial, sans-serif", "color": "#142b45"},
        title_font={"color": "#142b45"},
        legend={"font": {"color": "#142b45"}, "bgcolor": "rgba(255,255,255,0.92)"},
        hoverlabel={"bgcolor": "#142b45", "font": {"color": "#ffffff"}},
    )
    chart.update_xaxes(
        color="#142b45",
        title_font={"color": "#142b45"},
        tickfont={"color": "#475569"},
        gridcolor="#e2e8f0",
        zerolinecolor="#cbd5e1",
    )
    chart.update_yaxes(
        color="#142b45",
        title_font={"color": "#142b45"},
        tickfont={"color": "#475569"},
        gridcolor="#e2e8f0",
        zerolinecolor="#cbd5e1",
    )
    return chart


@st.cache_data(show_spinner=False)
def read_csv(relative_path: str) -> tuple[pd.DataFrame | None, str | None]:
    path = ROOT / relative_path
    if not path.is_file():
        return None, f"File not found: {relative_path}"
    try:
        return pd.read_csv(path), None
    except (OSError, UnicodeDecodeError, pd.errors.ParserError, ValueError) as exc:
        return None, f"Could not read {relative_path}: {exc}"


@st.cache_data(show_spinner=False)
def read_json(relative_path: str) -> tuple[dict[str, Any] | None, str | None]:
    path = ROOT / relative_path
    if not path.is_file():
        return None, f"File not found: {relative_path}"
    try:
        with path.open(encoding="utf-8") as file:
            value = json.load(file)
        if not isinstance(value, dict):
            return None, f"Expected a JSON object in {relative_path}"
        return value, None
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return None, f"Could not read {relative_path}: {exc}"


def load_csv_data(relative_path: str, required: bool = False) -> pd.DataFrame | None:
    frame, error = read_csv(relative_path)
    if error:
        if required:
            st.error(error)
            st.stop()
        st.warning(error)
    return frame


def validate_columns(
    frame: pd.DataFrame | None, required_columns: set[str], label: str, required: bool = False
) -> pd.DataFrame | None:
    if frame is None:
        return None
    missing = required_columns.difference(frame.columns)
    if missing:
        message = f"{label} is missing required columns: {', '.join(sorted(missing))}"
        if required:
            st.error(message)
            st.stop()
        st.warning(message)
        return None
    return frame


def merge_optional_fields(
    base: pd.DataFrame, extra: pd.DataFrame | None, columns: list[str]
) -> pd.DataFrame:
    if extra is None or "device_id" not in extra.columns:
        return base
    selected = [column for column in columns if column in extra.columns and column not in base.columns]
    if not selected:
        return base
    right = extra[["device_id", *selected]].drop_duplicates("device_id")
    return base.merge(right, on="device_id", how="left", validate="one_to_one")


def prepare_households(
    household_frame: pd.DataFrame,
    risk_frame: pd.DataFrame | None,
    features_frame: pd.DataFrame | None,
    signals_frame: pd.DataFrame | None,
    extra_frame: pd.DataFrame | None,
) -> pd.DataFrame:
    households = household_frame.copy()
    if risk_frame is not None and {"device_id", "score", "tier"}.issubset(risk_frame.columns):
        risk_columns = [
            column
            for column in ("device_id", "score", "tier", "drivers", "evidence")
            if column in risk_frame.columns
        ]
        risk = risk_frame[risk_columns].drop_duplicates("device_id")
        households = households.drop(
            columns=[column for column in ("score", "tier", "drivers", "evidence") if column in households.columns]
        ).merge(risk, on="device_id", how="left", validate="one_to_one")

    households = merge_optional_fields(
        households,
        features_frame,
        [
            "data_coverage",
            "soh_slope_pm",
            "imb_slope_pm",
            "imb_mean",
            "imb_max",
            "days_temp_over35_pct",
            "days_soc_below20_pct",
            "outage_events",
            "outage_median_min",
        ],
    )
    households = merge_optional_fields(
        households,
        signals_frame,
        [
            "e04_last60d",
            "imb_max_last30",
            "imb_max_last14",
            "outage_soc_start_mean",
            "outage_evening_share",
            "outage_night_share",
        ],
    )
    households = merge_optional_fields(
        households,
        extra_frame,
        [
            "ov_days_pct",
            "p99_load_w",
            "p999_load_w",
            "reports_faults",
            "soh_slope_pm_clean",
            "months_to_80_soh",
            "imb_last30",
            "replaced_on",
        ],
    )
    for column in (
        "score",
        "rated_w",
        "rated_va",
        "system_voltage_v",
        "battery_capacity_ah",
        "battery_age_months",
        "load_kwh_day",
        "load_max_w",
        "load_peak_ratio",
        "pv_capacity_wp",
        "pv_p995_ratio",
        "outage_hours",
        "data_coverage",
        "ov_days_pct",
        "p99_load_w",
    ):
        if column in households:
            households[column] = pd.to_numeric(households[column], errors="coerce")
    households["tier"] = households["tier"].fillna("UNRATED")
    households["drivers"] = households.get("drivers", pd.Series("", index=households.index)).fillna("")
    return households


def format_number(value: Any, suffix: str = "", decimals: int = 1) -> str:
    number = pd.to_numeric(pd.Series([value]), errors="coerce").iloc[0]
    return "Not available" if pd.isna(number) else f"{number:,.{decimals}f}{suffix}"


def display_tier_chart(frame: pd.DataFrame, title: str) -> None:
    counts = (
        frame["tier"].value_counts()
        .reindex(TIER_ORDER + [tier for tier in frame["tier"].unique() if tier not in TIER_ORDER], fill_value=0)
        .rename_axis("Risk category")
        .reset_index(name="Households")
    )
    chart = px.bar(
        counts,
        x="Households",
        y="Risk category",
        color="Risk category",
        color_discrete_map=TIER_COLORS,
        category_orders={"Risk category": list(reversed(counts["Risk category"].tolist()))},
        title=title,
    )
    chart.update_layout(showlegend=False, margin=dict(l=10, r=10, t=55, b=10), height=320)
    st.plotly_chart(style_chart(chart), use_container_width=True)


def show_household_table(frame: pd.DataFrame) -> None:
    columns = [
        column
        for column in (
            "device_id",
            "area",
            "system_type",
            "model",
            "score",
            "tier",
            "drivers",
            "outage_hours",
            "load_peak_ratio",
            "pv_p995_ratio",
        )
        if column in frame.columns
    ]
    st.dataframe(
        frame[columns].sort_values(["score", "device_id"], ascending=[False, True], na_position="last"),
        use_container_width=True,
        hide_index=True,
        column_config={
            "score": st.column_config.NumberColumn("Risk score", format="%.0f"),
            "outage_hours": st.column_config.NumberColumn("Outage hours", format="%.1f"),
            "load_peak_ratio": st.column_config.NumberColumn("Peak / rated load", format="%.2f"),
            "pv_p995_ratio": st.column_config.NumberColumn("PV peak / capacity", format="%.2f"),
        },
    )


def make_catalogue_recommendations(
    household: pd.Series, catalogue: pd.DataFrame | None
) -> list[dict[str, Any]]:
    if catalogue is None or not {"sku", "category", "product_name"}.issubset(catalogue.columns):
        return []

    items = catalogue.copy()
    items["category"] = items["category"].astype(str).str.lower()
    for column in ("system_voltage_v", "rated_w", "price_inr"):
        if column in items:
            items[column] = pd.to_numeric(items[column], errors="coerce")
        else:
            items[column] = float("nan")
    items["battery_ah"] = pd.to_numeric(
        items["product_name"].astype(str).str.extract(r"(\d+)\s*Ah", flags=re.IGNORECASE)[0],
        errors="coerce",
    )
    recommendations: list[dict[str, Any]] = []
    drivers = set(str(household.get("drivers", "")).split(";"))

    if "OVERLOAD" in drivers and pd.notna(household.get("p99_load_w")):
        compatible = items[items["category"] == str(household.get("system_type", "")).lower()]
        voltage = household.get("system_voltage_v")
        if pd.notna(voltage) and "system_voltage_v" in compatible:
            compatible = compatible[compatible["system_voltage_v"] == float(voltage)]
        if "solar_input" in compatible and household.get("system_type") == "solar_hybrid":
            compatible = compatible[compatible["solar_input"].astype(str).str.lower().isin(["true", "1"])]
        compatible = compatible[compatible["rated_w"] >= float(household["p99_load_w"])]
        compatible = compatible.sort_values(["rated_w", "price_inr"], na_position="last").head(3)
        for _, product in compatible.iterrows():
            recommendations.append(
                {
                    "Product": product["product_name"],
                    "SKU": product["sku"],
                    "Listed price (INR)": product.get("price_inr"),
                    "Why it appears": (
                        f"Same system category and voltage; catalogue rating meets the observed "
                        f"p99 load ({household['p99_load_w']:.0f} W). Installer must confirm surge "
                        "load and system compatibility."
                    ),
                }
            )

    chemistry = str(household.get("battery_chemistry", "")).lower()
    if chemistry in {"lfp", "lead_acid"} and (
        "BATTERY_WEAR" in drivers
        or "OLD_LEAD_ACID" in drivers
        or (pd.notna(household.get("months_to_80_soh")) and household.get("months_to_80_soh") <= 24)
    ):
        battery_items = items[items["category"] == "battery"].copy()
        sku = battery_items["sku"].astype(str).str.upper()
        battery_items = battery_items[
            sku.str.startswith("BAT-LFP" if chemistry == "lfp" else "BAT-TUB")
        ]
        voltage = household.get("system_voltage_v")
        capacity = household.get("battery_capacity_ah")
        if pd.notna(voltage):
            battery_items = battery_items[battery_items["system_voltage_v"] == float(voltage)]
        if pd.notna(capacity):
            battery_items = battery_items[battery_items["battery_ah"] >= float(capacity)]
        battery_items = battery_items.sort_values(["battery_ah", "price_inr"], na_position="last").head(3)
        for _, product in battery_items.iterrows():
            recommendations.append(
                {
                    "Product": product["product_name"],
                    "SKU": product["sku"],
                    "Listed price (INR)": product.get("price_inr"),
                    "Why it appears": (
                        "Catalogue chemistry and voltage match the recorded system, and listed Ah is "
                        "not below the recorded capacity. This is a shortlist only; confirm BMS, wiring, "
                        "series/parallel configuration, and warranty with an installer."
                    ),
                }
            )

        service = items[items["sku"].astype(str) == "SVC-HEALTH-PLAN"]
        for _, product in service.iterrows():
            recommendations.append(
                {
                    "Product": product["product_name"],
                    "SKU": product["sku"],
                    "Listed price (INR)": product.get("price_inr"),
                    "Why it appears": "Battery-related risk signal; catalogue describes monitoring and two service visits.",
                }
            )

    pv_ratio = household.get("pv_p995_ratio")
    if pd.notna(pv_ratio) and pv_ratio < 0.3:
        service = items[items["sku"].astype(str) == "SVC-CONFIG"]
        for _, product in service.iterrows():
            recommendations.append(
                {
                    "Product": product["product_name"],
                    "SKU": product["sku"],
                    "Listed price (INR)": product.get("price_inr"),
                    "Why it appears": (
                        f"Measured peak PV was {pv_ratio:.0%} of recorded installed capacity. "
                        "This indicates an inspection candidate, not a confirmed panel fault."
                    ),
                }
            )
    return recommendations


def show_overview(
    households: pd.DataFrame, areas: pd.DataFrame | None
) -> None:
    st.subheader("Executive overview")
    total = households["device_id"].nunique()
    call_week = int((households["tier"] == "CALL THIS WEEK").sum())
    call_month = int((households["tier"] == "CALL THIS MONTH").sum())
    mean_outage = households["outage_hours"].mean() if "outage_hours" in households else float("nan")
    peak_area = None
    if areas is not None and {"area", "outage_hours_per_unit"}.issubset(areas.columns) and not areas.empty:
        peak_area = areas.sort_values("outage_hours_per_unit", ascending=False).iloc[0]

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Households / devices", f"{total:,}")
    k2.metric("Call this week", f"{call_week:,}", help="Risk category assigned by the existing rule-based scoring output.")
    k3.metric("Call this month", f"{call_month:,}")
    k4.metric("Mean recorded outage exposure", format_number(mean_outage, " h"))

    if peak_area is not None:
        st.info(
            f"Priority area by recorded outage hours per unit: **{peak_area['area']}** "
            f"({format_number(peak_area['outage_hours_per_unit'], ' h/unit')}). "
            "This is a ranking of the current fleet observations, not a population-wide outage estimate."
        )
        st.caption(
            "The area scorecard is a pre-aggregated full-fleet export; sidebar filters affect household KPIs "
            "and customer results, not these area aggregates."
        )

    left, right = st.columns([1, 1.4])
    with left:
        display_tier_chart(households, "Households by risk category")
    with right:
        st.markdown("#### Area-level risk indicators")
        if areas is None or not {"area", "outage_hours_per_unit", "pct_units_call_this_week"}.issubset(areas.columns):
            st.info("Area scorecard is unavailable or does not include the expected risk indicators.")
        else:
            chart = px.scatter(
                areas,
                x="outage_hours_per_unit",
                y="pct_units_call_this_week",
                size="units",
                color="area_type" if "area_type" in areas.columns else None,
                hover_name="area",
                hover_data={"units": True, "outage_hours_per_unit": ":.1f", "pct_units_call_this_week": ":.1f"},
                labels={
                    "outage_hours_per_unit": "Recorded outage hours / unit",
                    "pct_units_call_this_week": "Units in “call this week” tier (%)",
                    "area_type": "Area type",
                },
                title="Outage exposure and household urgency by area",
            )
            chart.update_layout(height=390, margin=dict(l=10, r=10, t=55, b=10))
            st.plotly_chart(style_chart(chart), use_container_width=True)

    st.markdown("#### Highest-priority households")
    show_household_table(households.sort_values("score", ascending=False, na_position="last").head(10))


def show_customer_risk(households: pd.DataFrame, filtered: pd.DataFrame) -> None:
    st.subheader("Customer risk analysis")
    query = st.text_input("Search by device, model, or area", placeholder="For example: SV-0044 or Whitefield")
    search_frame = filtered
    if query.strip():
        term = query.strip().lower()
        searchable = search_frame.astype(str).apply(lambda column: column.str.lower().str.contains(term, regex=False))
        search_frame = search_frame[searchable.any(axis=1)]

    st.caption(f"{len(search_frame):,} households match the current filters.")
    show_household_table(search_frame)
    if search_frame.empty:
        st.info("No households match this search and filter combination.")
        return

    choice = st.selectbox("Inspect household evidence", search_frame["device_id"].tolist())
    row = search_frame.set_index("device_id").loc[choice]
    c1, c2, c3 = st.columns(3)
    c1.metric("Risk score", format_number(row.get("score"), decimals=0))
    c2.metric("Risk category", str(row.get("tier", "UNRATED")))
    c3.metric("Area", str(row.get("area", "Not available")))

    evidence = row.get("evidence")
    if isinstance(evidence, str) and evidence.strip():
        st.markdown("#### Explainable indicators")
        for item in evidence.split(" | "):
            st.markdown(f"- {item}")
    else:
        drivers = [item for item in str(row.get("drivers", "")).split(";") if item]
        if drivers:
            st.markdown("#### Risk drivers")
            st.write(", ".join(drivers))
        else:
            st.info("No risk drivers were recorded for this household in the available output.")

    metric_columns = [
        ("Battery age", "battery_age_months", " months"),
        ("Recorded outage exposure", "outage_hours", " h"),
        ("Peak load / rated power", "load_peak_ratio", "×"),
        ("Peak PV / installed capacity", "pv_p995_ratio", "×"),
        ("Data coverage", "data_coverage", ""),
    ]
    detail_columns = st.columns(len(metric_columns))
    for column, (label, key, suffix) in zip(detail_columns, metric_columns):
        value = row.get(key)
        if key == "data_coverage" and pd.notna(value):
            value = float(value) * 100
            suffix = "%"
        column.metric(label, format_number(value, suffix))


def show_location_intelligence(areas: pd.DataFrame | None, outages: pd.DataFrame | None) -> None:
    st.subheader("Location intelligence")
    if areas is None:
        st.info("Area scorecard is missing; location analysis cannot be displayed.")
        return

    if "outage_hours_per_unit" in areas.columns:
        rank_columns = [
            column
            for column in (
                "outage_hours_per_unit",
                "outage_events_per_unit",
                "pct_units_call_this_week",
                "share_outages_over_60min",
            )
            if column in areas.columns
        ]
        if not rank_columns:
            st.dataframe(areas, use_container_width=True, hide_index=True)
            return
        sort_column = st.selectbox(
            "Rank areas by",
            rank_columns,
            format_func=lambda column: column.replace("_", " ").title(),
        )
        ranked = areas.sort_values(sort_column, ascending=False, na_position="last")
        st.markdown(
            f"**Priority area:** {ranked.iloc[0]['area']} — highest recorded "
            f"{sort_column.replace('_', ' ')} in this scorecard."
        )
        chart = px.bar(
            ranked,
            x="outage_hours_per_unit",
            y="area",
            orientation="h",
            color="area_type" if "area_type" in ranked.columns else None,
            hover_data=[
                column
                for column in ("units", "outage_events_per_unit", "outage_p90_min", "pct_units_call_this_week")
                if column in ranked.columns
            ],
            labels={"outage_hours_per_unit": "Recorded outage hours / unit", "area": "Area"},
            title="Annual recorded outage exposure per device",
        )
        chart.update_layout(height=440, yaxis={"categoryorder": "total ascending"}, margin=dict(l=10, r=10, t=55, b=10))
        st.plotly_chart(style_chart(chart), use_container_width=True)
    else:
        ranked = areas
        st.dataframe(ranked, use_container_width=True, hide_index=True)

    st.markdown("#### Area scorecard")
    st.dataframe(
        ranked,
        use_container_width=True,
        hide_index=True,
        column_config={
            "outage_hours_per_unit": st.column_config.NumberColumn(format="%.1f"),
            "outage_p90_min": st.column_config.NumberColumn(format="%.0f min"),
            "pct_units_call_this_week": st.column_config.NumberColumn(format="%.1f%%"),
            "avg_load_kwh_day": st.column_config.NumberColumn(format="%.1f kWh"),
        },
    )

    st.markdown("#### Outage duration comparison")
    if outages is None or not {"area", "duration_min_est"}.issubset(outages.columns):
        st.info("Outage event durations are unavailable.")
        return
    duration_frame = outages.copy()
    duration_frame["duration_min_est"] = pd.to_numeric(duration_frame["duration_min_est"], errors="coerce")
    if "confidence" in duration_frame.columns:
        confidence_options = sorted(duration_frame["confidence"].dropna().unique().tolist())
        chosen_confidence = st.multiselect("Confidence tier", confidence_options, default=confidence_options)
        duration_frame = duration_frame[duration_frame["confidence"].isin(chosen_confidence)]
    area_options = sorted(duration_frame["area"].dropna().unique().tolist())
    selected_areas = st.multiselect("Areas to compare", area_options, default=area_options)
    duration_frame = duration_frame[duration_frame["area"].isin(selected_areas)]
    if duration_frame.empty:
        st.info("No outage events match the selected confidence tiers and areas.")
        return
    chart = px.box(
        duration_frame,
        x="area",
        y="duration_min_est",
        color="area",
        points="outliers",
        hover_data=[column for column in ("confidence", "start_hour") if column in duration_frame.columns],
        labels={"area": "Area", "duration_min_est": "Estimated event duration (minutes)"},
        title="Observed outage-event duration distribution",
    )
    chart.update_layout(showlegend=False, height=430, xaxis_tickangle=-30, margin=dict(l=10, r=10, t=55, b=10))
    st.plotly_chart(style_chart(chart), use_container_width=True)


def show_product_recommendations(
    households: pd.DataFrame,
    catalogue: pd.DataFrame | None,
    params: dict[str, Any] | None,
) -> None:
    st.subheader("Product recommendations")
    if catalogue is None:
        st.info("The product catalogue is missing.")
        return

    household_lookup = households.set_index("device_id")
    selected = st.selectbox(
        "Select household",
        households["device_id"].tolist(),
        format_func=lambda device_id: (
            f"{device_id} · {household_lookup.loc[device_id, 'area']} · "
            f"{household_lookup.loc[device_id, 'tier']}"
        ),
    )
    household = household_lookup.loc[selected]
    st.caption(
        f"{household.get('model', 'System not specified')} · "
        f"{household.get('system_type', 'type unavailable')} · "
        f"{household.get('battery_chemistry', 'battery type unavailable')} battery"
    )
    recommendations = make_catalogue_recommendations(household, catalogue)
    if recommendations:
        st.markdown("#### Evidence-based catalogue shortlist")
        st.caption(
            "Shortlist criteria use recorded system type, voltage, risk drivers, and observed load/PV fields. "
            "It is not a confirmed engineering design or a savings estimate."
        )
        recommendation_frame = pd.DataFrame(recommendations)
        st.dataframe(
            recommendation_frame,
            use_container_width=True,
            hide_index=True,
            column_config={"Listed price (INR)": st.column_config.NumberColumn(format="₹%.0f")},
        )
    else:
        st.info(
            "No catalogue item met the available evidence and compatibility checks for this household. "
            "No product recommendation has been inferred."
        )

    st.markdown("#### Available products")
    available = catalogue.copy()
    if "category" in available.columns:
        categories = sorted(available["category"].dropna().astype(str).unique().tolist())
        chosen_categories = st.multiselect("Filter catalogue categories", categories, default=categories)
        available = available[available["category"].astype(str).isin(chosen_categories)]
    st.dataframe(
        available,
        use_container_width=True,
        hide_index=True,
        column_config={"price_inr": st.column_config.NumberColumn("Listed price (INR)", format="₹%.0f")},
    )
    st.caption("Prices are copied from the supplied catalogue; they are not current quotations.")

    st.markdown("#### Financial and sizing assumptions available")
    if not params:
        st.info("Parameter file is missing; no financial assumptions are available.")
    else:
        assumption_columns = st.columns(3)
        yield_value = params.get("pv_yield_kwh_per_kwp_day_fleet")
        assumption_columns[0].metric(
            "Fleet PV yield reference",
            format_number(yield_value, " kWh/kWp/day", decimals=2),
        )
        life = params.get("lfp_life", {})
        if isinstance(life, dict):
            assumption_columns[1].metric(
                "LFP trend fit sample",
                f"{life.get('n_units', '—')} units",
                help=f"R² {life.get('r2', '—')}; this is a fitted fleet trend, not a warranty/lifespan guarantee.",
            )
        assumption_columns[2].metric(
            "Lead-acid life assumption",
            format_number(params.get("lead_acid_life_months"), " months", decimals=0),
        )
        if params.get("lead_acid_life_note"):
            st.caption(str(params["lead_acid_life_note"]))
        if isinstance(life, dict) and life.get("note"):
            st.caption(str(life["note"]))
        if "tariff" not in params:
            st.warning("No tariff inputs are present. The dashboard does not calculate bills, payback, or savings.")
        else:
            st.json(params["tariff"])


def numeric_value(value: Any) -> float | None:
    number = pd.to_numeric(pd.Series([value]), errors="coerce").iloc[0]
    return None if pd.isna(number) else float(number)


def make_personalized_recommendations(
    area: str,
    budget: float | None,
    requirement: str,
    existing_system_type: str | None,
    preferred_category: str | None,
    appliance_load_w: float,
    households: pd.DataFrame,
    areas: pd.DataFrame | None,
    catalogue: pd.DataFrame,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    area_rows = (
        areas[areas["area"].astype(str) == area]
        if areas is not None and "area" in areas
        else pd.DataFrame()
    )
    area_row = area_rows.iloc[0] if not area_rows.empty else pd.Series(dtype=object)
    cohort = households[households["area"].astype(str) == area].copy()
    if existing_system_type:
        cohort = cohort[cohort["system_type"].astype(str) == existing_system_type]

    cohort_tiers = cohort.get("tier", pd.Series(dtype=str)).astype(str).str.upper()
    urgent_share = (
        float(cohort_tiers.isin(["CALL THIS WEEK", "CALL THIS MONTH"]).mean())
        if not cohort.empty and not cohort_tiers.empty
        else None
    )
    battery_driver_share: float | None = None
    if not cohort.empty and "drivers" in cohort:
        battery_flags = cohort["drivers"].fillna("").astype(str).str.contains(
            r"(?:^|;)(?:BATTERY_WEAR|OLD_LEAD_ACID)(?:;|$)", case=False, regex=True
        )
        battery_driver_share = float(battery_flags.mean())

    reference_load: float | None = None
    if "p99_load_w" in cohort:
        loads = pd.to_numeric(cohort["p99_load_w"], errors="coerce").dropna()
        if not loads.empty:
            reference_load = float(loads.median())
    reference_voltage: float | None = None
    if "system_voltage_v" in cohort:
        voltages = pd.to_numeric(cohort["system_voltage_v"], errors="coerce").dropna()
        if not voltages.empty:
            reference_voltage = float(voltages.mode().iloc[0])
    reference_chemistry: str | None = None
    if "battery_chemistry" in cohort:
        chemistries = cohort["battery_chemistry"].dropna().astype(str).str.lower()
        chemistries = chemistries[~chemistries.isin(["none", ""])]
        if not chemistries.empty:
            reference_chemistry = str(chemistries.mode().iloc[0])

    area_outage = numeric_value(area_row.get("outage_hours_per_unit"))
    area_call_week = numeric_value(area_row.get("pct_units_call_this_week"))
    area_pv_yield = numeric_value(area_row.get("pv_yield_kwh_per_kwp_day"))
    outage_percentile: float | None = None
    pv_yield_percentile: float | None = None
    if areas is not None:
        for column, selected, target in (
            ("outage_hours_per_unit", area_outage, "outage"),
            ("pv_yield_kwh_per_kwp_day", area_pv_yield, "pv_yield"),
        ):
            if selected is None or column not in areas:
                continue
            values = pd.to_numeric(areas[column], errors="coerce").dropna()
            if not values.empty:
                percentile = float(values.rank(pct=True).loc[values.index[values == selected][0]])
                if target == "outage":
                    outage_percentile = percentile
                else:
                    pv_yield_percentile = percentile

    catalogue_items = catalogue.copy()
    categories = catalogue_items["category"].fillna("").astype(str).str.lower()
    if preferred_category:
        catalogue_items = catalogue_items[
            categories == preferred_category.lower()
        ].copy()

    battery_risk_present = battery_driver_share is not None and battery_driver_share > 0
    if requirement in {"Power backup", "Outage protection"}:
        relevant = catalogue_items["category"].fillna("").astype(str).str.lower().isin(
            ["home_ups", "solar_hybrid"]
        )
        if existing_system_type in {"home_ups", "solar_hybrid"}:
            products_voltage = pd.to_numeric(
                catalogue_items.get(
                    "system_voltage_v",
                    pd.Series(index=catalogue_items.index, dtype=float),
                ),
                errors="coerce",
            )
            matching_voltage = (
                products_voltage == reference_voltage
                if reference_voltage is not None
                else pd.Series(False, index=catalogue_items.index)
            )
            products_text = (
                catalogue_items["product_name"].fillna("").astype(str).str.lower()
            )
            chemistry_match = (
                products_text.str.contains("lfp", regex=False)
                if reference_chemistry == "lfp"
                else products_text.str.contains("lead-acid", regex=False)
                if reference_chemistry == "lead_acid"
                else pd.Series(False, index=catalogue_items.index)
            )
            relevant |= (
                catalogue_items["category"].fillna("").astype(str).str.lower().eq("battery")
                & matching_voltage
                & chemistry_match
            )
            if battery_risk_present:
                health_plan = products_text.str.contains("battery health plan", regex=False)
                relevant |= (
                    catalogue_items["category"].fillna("").astype(str).str.lower().eq("service")
                    & health_plan
                )
        candidates = catalogue_items[relevant].copy()
    elif requirement == "Solar adoption":
        category = catalogue_items["category"].fillna("").astype(str).str.lower()
        solar_input = catalogue_items.get(
            "solar_input", pd.Series("", index=catalogue_items.index)
        ).astype(str).str.lower().isin(["true", "1", "yes"])
        max_pv = pd.to_numeric(
            catalogue_items.get("max_pv_wp", pd.Series(index=catalogue_items.index, dtype=float)),
            errors="coerce",
        ).fillna(0)
        candidates = catalogue_items[
            category.isin(["solar_hybrid", "grid_tie_solar", "solar_kit"])
            | solar_input
            | (max_pv > 0)
        ].copy()
    else:
        prices = pd.to_numeric(
            catalogue_items.get("price_inr", pd.Series(index=catalogue_items.index, dtype=float)),
            errors="coerce",
        )
        candidates = catalogue_items[prices.notna() & (prices >= 0)].copy()

    underpowered_products: list[str] = []
    system_categories = {"home_ups", "solar_hybrid", "grid_tie_solar"}
    rated_power = pd.to_numeric(
        candidates.get("rated_w", pd.Series(index=candidates.index, dtype=float)),
        errors="coerce",
    )
    product_categories = candidates["category"].fillna("").astype(str).str.lower()
    underpowered = (
        product_categories.isin(system_categories)
        & rated_power.notna()
        & (rated_power < appliance_load_w)
    )
    if underpowered.any():
        underpowered_products = candidates.loc[underpowered, "product_name"].astype(str).tolist()
        candidates = candidates.loc[~underpowered].copy()

    price_column = pd.to_numeric(
        candidates.get("price_inr", pd.Series(index=candidates.index, dtype=float)),
        errors="coerce",
    )
    if requirement == "Cost optimization" and not candidates.empty:
        lowest_price = float(price_column.min())
        highest_price = float(price_column.max())
    else:
        lowest_price = highest_price = 0.0

    usable_energy = pd.to_numeric(
        candidates.get("usable_kwh", pd.Series(index=candidates.index, dtype=float)),
        errors="coerce",
    )
    runtimes = usable_energy * 1000 / appliance_load_w
    max_runtime = float(runtimes.max()) if runtimes.notna().any() else None

    recommendations: list[dict[str, Any]] = []
    backup_intent = requirement in {"Power backup", "Outage protection"}
    for index, product in candidates.iterrows():
        category = str(product.get("category", "")).lower()
        product_name = str(product.get("product_name", "Catalogue item"))
        listed_price = numeric_value(product.get("price_inr"))
        solar_input_value = str(product.get("solar_input", "")).strip().lower() in {
            "true",
            "1",
            "yes",
        }
        max_pv = numeric_value(product.get("max_pv_wp"))
        rated_w = numeric_value(product.get("rated_w"))
        voltage = numeric_value(product.get("system_voltage_v"))
        usable_kwh = numeric_value(product.get("usable_kwh"))
        description_value = product.get("description")
        description = (
            str(description_value).strip()
            if pd.notna(description_value)
            else ""
        )
        backup_hours = (
            usable_kwh * 1000 / appliance_load_w
            if usable_kwh is not None and usable_kwh > 0 and appliance_load_w > 0
            else None
        )

        reasons = (
            ["Has a recorded catalogue price and is ranked against other matching items by listed price."]
            if requirement == "Cost optimization"
            else [f"Matches {requirement.lower()} based on its recorded catalogue category or specifications."]
        )
        score = 30.0
        maximum = 30.0

        budget_status = "Pricing requires confirmation"
        if budget is not None and listed_price is not None:
            maximum += 25
            if listed_price <= budget:
                score += 25
                budget_status = "Within budget"
                reasons.append(f"Listed catalogue price ₹{listed_price:,.0f} is within the ₹{budget:,.0f} budget.")
            else:
                budget_status = "Over budget"
                reasons.append(f"Listed catalogue price ₹{listed_price:,.0f} exceeds the ₹{budget:,.0f} budget.")
        elif budget is None:
            budget_status = "Budget not provided" if listed_price is not None else "Pricing requires confirmation"
        else:
            reasons.append("No catalogue price is recorded; budget compatibility cannot be confirmed.")

        if existing_system_type:
            maximum += 5
            if category == existing_system_type.lower():
                score += 5
                reasons.append("Catalogue category matches the selected existing system type; this does not confirm electrical compatibility.")

        if rated_w is not None:
            maximum += 20
            score += 20
            reasons.append(
                f"Catalogue rated output ({rated_w:,.0f} W) meets the entered simultaneous appliance load "
                f"({appliance_load_w:,.0f} W)."
            )

        if usable_kwh is not None and usable_kwh > 0 and max_runtime is not None:
            maximum += 15
            score += 15 * min(backup_hours / max_runtime, 1)
            reasons.append(
                f"Estimated backup duration is {backup_hours:.2f} hours from catalogue usable energy "
                f"({usable_kwh:.2f} kWh) and entered appliance load ({appliance_load_w:,.0f} W)."
            )
        else:
            reasons.append(
                "Backup duration cannot be estimated: usable battery energy is not listed for this catalogue item."
            )

        if backup_intent and outage_percentile is not None:
            maximum += 15
            score += 15 * outage_percentile
            reasons.append(
                f"{area} records {format_number(area_outage, ' h/unit')} of outage exposure "
                f"({outage_percentile:.0%} percentile in the area scorecard)."
            )
        elif requirement == "Solar adoption" and pv_yield_percentile is not None:
            maximum += 15
            score += 15 * pv_yield_percentile
            reasons.append(
                f"The area scorecard records {format_number(area_pv_yield, ' kWh/kWp/day')} PV yield "
                f"({pv_yield_percentile:.0%} percentile among areas with a recorded value)."
            )

        if backup_intent and urgent_share is not None:
            maximum += 15
            score += 15 * urgent_share
            reasons.append(
                f"{urgent_share:.0%} of the selected area/system fleet reference is in a call-this-week "
                "or call-this-month risk tier."
            )

        if backup_intent:
            voltage_match = reference_voltage is not None and voltage is not None
            if voltage_match:
                maximum += 5
                if voltage == reference_voltage:
                    score += 5
                    reasons.append(f"Catalogue voltage matches the fleet reference voltage ({voltage:g} V).")
                else:
                    reasons.append(
                        f"Catalogue voltage ({voltage:g} V) differs from the fleet reference ({reference_voltage:g} V); confirm before considering."
                    )
        elif requirement == "Solar adoption":
            has_solar_spec = solar_input_value or (max_pv is not None and max_pv > 0)
            if has_solar_spec:
                maximum += 10
                score += 10
                solar_detail = (
                    f"Solar input is recorded up to {max_pv:,.0f} Wp."
                    if max_pv is not None and max_pv > 0
                    else "Catalogue marks solar input as available."
                )
                reasons.append(solar_detail)

        if requirement == "Cost optimization":
            maximum += 40
            if listed_price is not None:
                relative_price = (
                    1.0
                    if highest_price == lowest_price
                    else 1 - (listed_price - lowest_price) / (highest_price - lowest_price)
                )
                score += 40 * relative_price
                reasons.append(
                    "Ranked using its listed price relative to the other matching catalogue items; this is not an estimate of savings."
                )

        suitability = round(100 * score / maximum) if maximum else 0
        if category == "battery":
            if reference_chemistry and voltage is not None:
                chemistry_label = reference_chemistry.replace("_", " ")
                reasons.append(
                    f"Catalogue battery chemistry and voltage match the selected area/system reference "
                    f"({chemistry_label}, {voltage:g} V); confirm the customer's actual battery configuration."
                )
            reasons.append("This is a battery component, not a complete backup system; verify chemistry, wiring, and installation.")
        if category == "service":
            reasons.append("This is a service listing, not backup hardware.")

        recommendations.append(
            {
                "product": product,
                "name": product_name,
                "sku": product.get("sku", "Not listed"),
                "category": product.get("category", "Not listed"),
                "price": listed_price,
                "budget_status": budget_status,
                "score": suitability,
                "rated_w": rated_w,
                "rated_va": numeric_value(product.get("rated_va")),
                "voltage": voltage,
                "usable_kwh": usable_kwh,
                "backup_hours": backup_hours,
                "max_pv_wp": max_pv,
                "reasons": reasons,
                "description": description,
                "index": index,
            }
        )

    budget_shortfall = False
    if budget is not None:
        priced = [item for item in recommendations if item["price"] is not None]
        in_budget = [item for item in priced if item["price"] <= budget]
        budget_shortfall = bool(priced) and not in_budget
        if in_budget:
            recommendations.sort(
                key=lambda item: (
                    0 if item["price"] is not None and item["price"] <= budget else 1,
                    -item["score"],
                    item["price"] if item["price"] is not None else float("inf"),
                )
            )
        elif priced:
            recommendations.sort(
                key=lambda item: (
                    item["price"] is None,
                    item["price"] - budget if item["price"] is not None else float("inf"),
                    -item["score"],
                )
            )
        else:
            recommendations.sort(key=lambda item: -item["score"])
    else:
        recommendations.sort(
            key=lambda item: (
                -item["score"],
                -(item["backup_hours"] or 0),
                item["price"] if item["price"] is not None else float("inf"),
            )
        )
    context = {
        "area_outage": area_outage,
        "area_call_week": area_call_week,
        "area_pv_yield": area_pv_yield,
        "urgent_share": urgent_share,
        "cohort_count": len(cohort),
        "reference_load": reference_load,
        "reference_voltage": reference_voltage,
        "underpowered_products": underpowered_products,
        "budget_shortfall": budget_shortfall,
    }
    return recommendations, context


def show_personalized_service_finder(
    households: pd.DataFrame,
    areas: pd.DataFrame | None,
    catalogue: pd.DataFrame | None,
) -> None:
    st.subheader("Personalized service finder")
    if households.empty:
        st.info("Household data is unavailable; location-based recommendations cannot be generated.")
        return
    if catalogue is None or catalogue.empty:
        st.info("The product catalogue is unavailable; no recommendations can be generated.")
        return

    area_options = sorted(households["area"].dropna().astype(str).unique().tolist())
    system_types = sorted(households["system_type"].dropna().astype(str).unique().tolist())
    categories = sorted(catalogue["category"].dropna().astype(str).unique().tolist())
    requirements = ["Power backup", "Solar adoption", "Outage protection", "Cost optimization"]
    if not area_options or not categories:
        st.info("The available household areas or catalogue categories are missing.")
        return

    appliance_rows: list[dict[str, Any]] = [
        {"Appliance": "Fan", "Rated power (W)": 75, "Quantity": 2}
    ]
    saved_request = st.session_state.get("personalized_service_finder_request")
    saved_appliances = (
        saved_request.get("appliances")
        if isinstance(saved_request, dict)
        else None
    )
    if isinstance(saved_appliances, list) and saved_appliances:
        restored_rows: list[dict[str, Any]] = []
        for item in saved_appliances:
            if not isinstance(item, dict):
                restored_rows = []
                break
            name_value = item.get("name")
            name = str(name_value).strip() if pd.notna(name_value) else ""
            watts = numeric_value(item.get("watts"))
            quantity = numeric_value(item.get("quantity"))
            if (
                not name
                or watts is None
                or watts <= 0
                or quantity is None
                or quantity <= 0
                or not quantity.is_integer()
            ):
                restored_rows = []
                break
            restored_rows.append(
                {
                    "Appliance": name,
                    "Rated power (W)": watts,
                    "Quantity": int(quantity),
                }
            )
        if restored_rows:
            appliance_rows = restored_rows

    with st.form("personalized_service_finder_form"):
        first_row, second_row = st.columns(2)
        selected_area = first_row.selectbox("Customer location", area_options)
        budget = second_row.number_input(
            "Available budget (INR) — optional",
            min_value=0.0,
            value=None,
            step=1000.0,
            format="%.0f",
            placeholder="Leave blank if unknown",
        )
        third_row, fourth_row = st.columns(2)
        selected_system_type = third_row.selectbox(
            "Existing system type (optional)",
            ["Not specified", *system_types],
            format_func=lambda value: value.replace("_", " ").title() if value != "Not specified" else value,
        )
        requirement = fourth_row.selectbox("Main requirement", requirements)
        selected_category = st.selectbox(
            "Preferred solution category",
            ["Any category", *categories],
        )
        st.markdown("#### Appliances expected to run during an outage")
        st.caption(
            "Enter rated watts from appliance labels and quantities. Every completed row is assumed to run at the same time."
        )
        appliance_details = st.data_editor(
            pd.DataFrame(appliance_rows),
            key="service_finder_appliances_v2",
            num_rows="dynamic",
            use_container_width=True,
            hide_index=True,
            column_config={
                "Appliance": st.column_config.TextColumn("Appliance", required=True),
                "Rated power (W)": st.column_config.NumberColumn(
                    "Rated power (W)", min_value=1, step=1, format="%.0f", required=True
                ),
                "Quantity": st.column_config.NumberColumn(
                    "Quantity", min_value=1, step=1, format="%d", required=True
                ),
            },
        )
        submitted = st.form_submit_button("Get recommendations", type="primary", use_container_width=True)

    if submitted:
        st.session_state.pop("personalized_service_finder_request", None)
        appliance_names = appliance_details["Appliance"].fillna("").astype(str).str.strip()
        appliance_watts = pd.to_numeric(appliance_details["Rated power (W)"], errors="coerce")
        appliance_quantities = pd.to_numeric(appliance_details["Quantity"], errors="coerce")
        has_values = appliance_names.ne("") | appliance_watts.notna()
        invalid_rows = has_values & (
            appliance_names.eq("")
            | appliance_watts.isna()
            | (appliance_watts <= 0)
            | appliance_quantities.isna()
            | (appliance_quantities <= 0)
            | (appliance_quantities % 1 != 0)
        )
        if invalid_rows.any():
            st.warning("Complete the appliance name, positive rated watts, and whole-number quantity for every started row.")
            return
        valid_rows = (
            appliance_names.ne("")
            & appliance_watts.gt(0)
            & appliance_quantities.gt(0)
            & appliance_quantities.mod(1).eq(0)
        )
        if not valid_rows.any():
            st.warning("Add at least one appliance with its rated watts and quantity to estimate backup duration.")
            return
        appliance_records = [
            {
                "name": appliance_names.loc[index],
                "watts": float(appliance_watts.loc[index]),
                "quantity": int(appliance_quantities.loc[index]),
            }
            for index in appliance_names.index[valid_rows]
        ]
        st.session_state["personalized_service_finder_request"] = {
            "area": selected_area,
            "budget": budget,
            "system_type": None if selected_system_type == "Not specified" else selected_system_type,
            "requirement": requirement,
            "category": None if selected_category == "Any category" else selected_category,
            "appliances": appliance_records,
        }

    request = st.session_state.get("personalized_service_finder_request")
    if not request:
        st.info("Enter the customer requirements and select **Get recommendations** to see a transparent catalogue-based shortlist.")
        return
    required_request_fields = {
        "area",
        "budget",
        "system_type",
        "requirement",
        "category",
        "appliances",
    }
    if not isinstance(request, dict) or not required_request_fields.issubset(request):
        st.session_state.pop("personalized_service_finder_request", None)
        st.info("Finder inputs have changed. Add appliance details and submit the form again.")
        return

    appliance_records = request["appliances"]
    if not isinstance(appliance_records, list) or not appliance_records or not all(
        isinstance(item, dict) for item in appliance_records
    ):
        st.session_state.pop("personalized_service_finder_request", None)
        st.info("Saved appliance details are incomplete. Enter the appliance wattage and quantity, then submit again.")
        return

    appliance_frame = pd.DataFrame(appliance_records)
    if not {"name", "watts", "quantity"}.issubset(appliance_frame.columns):
        st.session_state.pop("personalized_service_finder_request", None)
        st.info("Saved appliance details are incomplete. Enter the appliance wattage and quantity, then submit again.")
        return

    appliance_names = appliance_frame["name"].fillna("").astype(str).str.strip()
    appliance_watts = pd.to_numeric(appliance_frame["watts"], errors="coerce")
    appliance_quantities = pd.to_numeric(appliance_frame["quantity"], errors="coerce")
    valid_rows = (
        appliance_names.ne("")
        & appliance_watts.gt(0)
        & appliance_quantities.gt(0)
        & appliance_quantities.mod(1).eq(0)
    )
    if not valid_rows.all():
        st.session_state.pop("personalized_service_finder_request", None)
        st.info("Saved appliance details are incomplete. Enter the appliance wattage and quantity, then submit again.")
        return
    appliance_load_w = float((appliance_watts * appliance_quantities).sum())

    recommendations, context = make_personalized_recommendations(
        request["area"],
        request["budget"],
        request["requirement"],
        request["system_type"],
        request["category"],
        appliance_load_w,
        households,
        areas,
        catalogue,
    )

    st.markdown("#### Entered appliance load")
    appliance_columns = st.columns(2)
    appliance_columns[0].metric(
        "Simultaneous rated load",
        format_number(appliance_load_w, " W", decimals=0),
    )
    appliance_columns[1].metric("Appliances entered", f"{len(appliance_records):,}")
    with st.expander("Appliance details"):
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "Appliance": item["name"],
                        "Rated power (W)": item["watts"],
                        "Quantity": item["quantity"],
                        "Combined load (W)": item["watts"] * item["quantity"],
                    }
                    for item in appliance_records
                ]
            ),
            use_container_width=True,
            hide_index=True,
        )
    st.caption(
        "Backup duration = catalogue usable battery energy (kWh) × 1,000 ÷ entered simultaneous load (W). "
        "This assumes all listed appliances run continuously at their rated load; it excludes inverter losses, "
        "startup surge, battery aging, and solar generation."
    )

    st.markdown("#### Location and fleet context")
    context_columns = st.columns(3)
    context_columns[0].metric(
        "Recorded outage exposure",
        format_number(context["area_outage"], " h/unit"),
    )
    context_columns[1].metric(
        "Area in call-this-week tier",
        format_number(context["area_call_week"], "%", decimals=1),
    )
    context_columns[2].metric("Fleet reference units", f"{context['cohort_count']:,}")
    if context["urgent_share"] is not None:
        reference_details = (
            f"{context['urgent_share']:.0%} of the selected area/system fleet reference is in a "
            "call-this-week or call-this-month tier."
        )
        if context["reference_load"] is not None:
            reference_details += (
                f" Median observed p99 load: {context['reference_load']:,.0f} W."
            )
        if context["reference_voltage"] is not None:
            reference_details += f" Most common recorded system voltage: {context['reference_voltage']:g} V."
        st.caption(
            reference_details
            + " These are historical fleet observations, not measurements for the customer."
        )

    if context["underpowered_products"]:
        st.info(
            "Excluded products with catalogue rated output below the entered load: "
            + ", ".join(context["underpowered_products"])
            + "."
        )

    if not recommendations:
        st.info(
            "No catalogue items matched this requirement and category using the available recorded fields. "
            "Try another category or requirement; no unsupported recommendation has been inferred."
        )
        return

    if request["budget"] is not None and context["budget_shortfall"]:
        closest = next(item for item in recommendations if item["price"] is not None)
        amount_over = closest["price"] - request["budget"]
        st.warning(
            f"No priced product that meets the entered appliance load fits the ₹{request['budget']:,.0f} budget. "
            f"The closest listed alternative is {closest['name']} at ₹{closest['price']:,.0f} "
            f"(₹{amount_over:,.0f} over budget); alternatives below are ordered by price gap."
        )

    top_recommendations = recommendations[:3]
    st.markdown("#### Recommended products and services")
    st.caption(
        "Suitability scores are transparent rule-based rankings, not calibrated performance or savings estimates. "
        "Prices are catalogue listings; installation, compatibility, and final quotations require confirmation."
    )
    with st.expander("How suitability is scored"):
        st.markdown(
            """
            Scores start with 30 points for matching the selected requirement. When the relevant data exists,
            additional checks contribute: up to 25 for being within the entered budget, 5 for matching the
            selected existing-system category, up to 20 for rated output against entered appliance load, up to
            15 for estimated battery runtime relative to other catalogue items with usable-energy data, up to 15
            for local outage or PV-yield context, up to 15 for recorded fleet risk tiers, and up to 10 for
            available solar specifications. Cost optimization adds up to 40 points based on relative catalogue
            price. Rated products below the entered load are excluded. Scores are normalized over checks with
            available data; they are heuristic rankings, not calibrated probabilities, performance guarantees,
            savings, or engineering compatibility.
            """
        )

    cards = st.columns(2)
    for index, recommendation in enumerate(top_recommendations):
        with cards[index % 2]:
            with st.container(border=True):
                if index == 0:
                    badge = "CLOSEST ALTERNATIVE" if context["budget_shortfall"] else "BEST MATCH"
                    st.markdown(
                        f'<span class="best-match-badge">{badge}</span>',
                        unsafe_allow_html=True,
                    )
                st.markdown(f"### {recommendation['name']}")
                st.caption(f"Model / SKU: {recommendation['sku']} · Category: {recommendation['category']}")
                st.metric("Suitability score", f"{recommendation['score']}/100")
                if recommendation["price"] is None:
                    st.markdown("**Listed price:** Pricing requires confirmation")
                else:
                    st.markdown(f"**Listed price:** ₹{recommendation['price']:,.0f}")
                    if request["budget"] is not None and recommendation["price"] > request["budget"]:
                        st.markdown(f"**Above budget by:** ₹{recommendation['price'] - request['budget']:,.0f}")
                st.markdown(f"**Budget compatibility:** {recommendation['budget_status']}")
                rated_output = (
                    f"{recommendation['rated_w']:,.0f} W"
                    if recommendation["rated_w"] is not None
                    else "Not listed"
                )
                rated_va = (
                    f"{recommendation['rated_va']:,.0f} VA"
                    if recommendation["rated_va"] is not None
                    else "Not listed"
                )
                st.markdown(f"**Power rating:** {rated_output} · {rated_va}")
                st.markdown(
                    "**Battery usable energy:** "
                    + (
                        f"{recommendation['usable_kwh']:.2f} kWh"
                        if recommendation["usable_kwh"] is not None
                        else "Not listed"
                    )
                )
                st.markdown(
                    "**Estimated backup duration:** "
                    + (
                        f"{recommendation['backup_hours']:.2f} hours"
                        if recommendation["backup_hours"] is not None
                        else "Not available — usable battery energy is not listed"
                    )
                )
                st.write(recommendation["description"] or "Description not supplied in the catalogue.")
                st.markdown("**Why recommended**")
                for reason in recommendation["reasons"]:
                    st.markdown(f"- {reason}")

    st.markdown("#### Compare alternatives")
    comparison_rows: list[dict[str, Any]] = []
    for item in top_recommendations:
        row = {
            "Product": item["name"],
            "Model / SKU": item["sku"],
            "Category": item["category"],
            "Listed price (INR)": item["price"],
            "Budget compatibility": item["budget_status"],
            "Suitability score": item["score"],
            "Rated output (W)": item["rated_w"],
            "Rated capacity (VA)": item["rated_va"],
            "System voltage (V)": item["voltage"],
            "Usable battery energy (kWh)": item["usable_kwh"],
            "Estimated backup (hours)": item["backup_hours"],
            "Maximum PV input (Wp)": item["max_pv_wp"],
            "Wave type": item["product"].get("wave_type"),
            "Solar input": item["product"].get("solar_input"),
            "Product description": item["description"] or None,
            "Above budget (INR)": (
                max(item["price"] - request["budget"], 0)
                if request["budget"] is not None and item["price"] is not None
                else None
            ),
        }
        comparison_rows.append(row)
    st.dataframe(
        pd.DataFrame(comparison_rows),
        use_container_width=True,
        hide_index=True,
        column_config={
            "Listed price (INR)": st.column_config.NumberColumn(format="₹%.0f"),
            "Suitability score": st.column_config.NumberColumn(format="%d/100"),
            "Above budget (INR)": st.column_config.NumberColumn(format="₹%.0f"),
            "Rated output (W)": st.column_config.NumberColumn(format="%.0f W"),
            "Rated capacity (VA)": st.column_config.NumberColumn(format="%.0f VA"),
            "System voltage (V)": st.column_config.NumberColumn(format="%.0f V"),
            "Usable battery energy (kWh)": st.column_config.NumberColumn(format="%.2f kWh"),
            "Estimated backup (hours)": st.column_config.NumberColumn(format="%.2f h"),
            "Maximum PV input (Wp)": st.column_config.NumberColumn(format="%.0f Wp"),
        },
    )
    st.caption(
        "Product specifications and prices are shown only when present in the supplied catalogue. "
        "Inverter/hybrid catalogues do not list usable battery energy, so their backup duration is unavailable. "
        "Battery listings are components, not complete backup systems. Confirm chemistry, configuration, "
        "system sizing, installation scope, and final price before purchase."
    )


def show_data_quality(
    summary: dict[str, Any] | None,
    per_unit: pd.DataFrame | None,
    households: pd.DataFrame,
    params: dict[str, Any] | None,
) -> None:
    st.subheader("Data quality and limitations")
    if summary:
        metrics = [
            ("Rows retained", summary.get("rows_clean"), ""),
            ("Exact duplicates removed", summary.get("exact_duplicates_removed"), ""),
            ("Conflicting duplicate rows", summary.get("conflicting_duplicate_rows"), ""),
            ("Out-of-window rows removed", summary.get("outside_window_dropped"), ""),
            ("Invalid SOC values nulled", summary.get("soc_invalid_nulled"), ""),
            ("Temperature sentinels nulled", summary.get("temp_sentinel_nulled"), ""),
        ]
        columns = st.columns(3)
        for column, (label, value, suffix) in zip(columns * 2, metrics):
            column.metric(label, format_number(value, suffix, decimals=0))
        st.caption(
            f"Source rows: {format_number(summary.get('rows_raw'), decimals=0)} · "
            f"Units: {format_number(summary.get('units'), decimals=0)} · "
            f"Window: {summary.get('ts_min', 'not recorded')} to {summary.get('ts_max', 'not recorded')}"
        )
        fw2_diff = summary.get("fw2_vs_parquet_units_differing")
        if isinstance(fw2_diff, dict):
            differences = sum(int(value) for value in fw2_diff.values() if pd.notna(value))
            if differences == 0:
                st.success("Saved QA summary reports no firmware-2 CSV/parquet row-count or numeric-sum mismatches.")
            else:
                st.warning(f"Saved QA summary reports {differences} firmware-2 comparison mismatches.")
    else:
        st.info("The data-quality summary file is unavailable.")

    if per_unit is not None:
        st.markdown("#### Per-device quality checks")
        columns = [
            column
            for column in (
                "device_id",
                "gen",
                "rows_raw",
                "rows_clean",
                "exact_duplicates_removed",
                "rows_outside_window_dropped",
                "conflicting_duplicate_rows",
                "soc_invalid_nulled",
                "temp_minus40_sentinel_nulled",
                "id_mismatch_vs_filename",
                "id_not_in_devices",
                "ts_unparseable",
            )
            if column in per_unit.columns
        ]
        st.dataframe(per_unit[columns], use_container_width=True, hide_index=True)

    if "data_coverage" in households:
        coverage = households[["device_id", "area", "data_coverage"]].copy()
        coverage["data_coverage_pct"] = pd.to_numeric(coverage["data_coverage"], errors="coerce") * 100
        st.markdown("#### Analytical coverage by device")
        st.dataframe(
            coverage[["device_id", "area", "data_coverage_pct"]].sort_values(
                "data_coverage_pct", na_position="first"
            ),
            use_container_width=True,
            hide_index=True,
            column_config={"data_coverage_pct": st.column_config.NumberColumn("Mean daily coverage (%)", format="%.1f%%")},
        )

    st.markdown("#### Interpretation limits")
    st.markdown(
        """
        - Risk scores and categories are rule-based triage indicators, not calibrated failure probabilities.
        - Outage events are inferred from voltage readings and area corroboration; they are not utility-confirmed outage records.
        - Daily energy estimates and PV yield depend on the existing pipeline’s averaging and coverage assumptions.
        - Product shortlists only check the catalogue fields available here. Confirm installation, surge capacity, battery/BMS compatibility,
          wiring, warranty, and site conditions before quoting or recommending a purchase.
        - Catalogue prices and the recorded fleet-life assumptions are not live quotes or guarantees. No tariff is supplied, so no savings,
          bill reductions, or payback are displayed.
        """
    )
    if params and params.get("pv_yield_note"):
        st.caption(f"PV yield note: {params['pv_yield_note']}")


def main() -> None:
    st.markdown(
        """
        <div class="hero">
          <h1>THE SILENT FLEET</h1>
          <p>Field operations intelligence · household risk · area resilience · catalogue-backed actions</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    household_frame = validate_columns(
        load_csv_data("deliverables/data/households.csv", required=True),
        {"device_id", "area", "system_type", "model", "score", "tier", "drivers"},
        "Household export",
        required=True,
    )
    if household_frame is None:
        st.error("Household export could not be loaded.")
        st.stop()

    area_frame = validate_columns(
        load_csv_data("deliverables/data/area_scorecard.csv"),
        {"area", "units", "outage_hours_per_unit"},
        "Area scorecard",
    )
    outage_frame = validate_columns(
        load_csv_data("deliverables/data/area_outage_durations.csv"),
        {"area", "duration_min_est"},
        "Outage events",
    )
    catalogue_frame = validate_columns(
        load_csv_data("deliverables/data/catalogue.csv"),
        {"sku", "category", "product_name"},
        "Product catalogue",
    )
    risk_frame = validate_columns(
        load_csv_data("work/unit_risk.csv"),
        {"device_id", "score", "tier"},
        "Unit risk output",
    )
    features_frame = validate_columns(
        load_csv_data("work/unit_features.csv"),
        {"device_id"},
        "Unit features",
    )
    signals_frame = validate_columns(
        load_csv_data("work/unit_signals.csv"),
        {"device_id"},
        "Unit signals",
    )
    extra_frame = validate_columns(
        load_csv_data("work/unit_extra.csv"),
        {"device_id"},
        "Unit extra signals",
    )
    per_unit_quality = validate_columns(
        load_csv_data("work/dq_per_unit.csv"),
        {"device_id"},
        "Per-unit quality checks",
    )
    quality_summary, summary_error = read_json("work/dq_summary.json")
    if summary_error:
        st.warning(summary_error)
    params, params_error = read_json("deliverables/data/params.json")
    if params_error:
        st.warning(params_error)

    households = prepare_households(
        household_frame,
        risk_frame,
        features_frame,
        signals_frame,
        extra_frame,
    )
    if households["device_id"].duplicated().any():
        st.error("Household data contains duplicate device IDs; refusing to present ambiguous customer records.")
        st.stop()

    page = st.sidebar.radio(
        "Dashboard sections",
        [
            "Executive overview",
            "Customer risk analysis",
            "Location intelligence",
            "Product recommendations",
            "Personalized service finder",
            "Data quality",
        ],
    )
    st.sidebar.markdown("---")
    filtered = households
    if page in ("Executive overview", "Customer risk analysis"):
        st.sidebar.markdown("### Fleet filters")
        area_options = sorted(households["area"].dropna().astype(str).unique().tolist())
        system_options = sorted(households["system_type"].dropna().astype(str).unique().tolist())
        tier_options = [tier for tier in TIER_ORDER if tier in households["tier"].unique()]
        tier_options += sorted(set(households["tier"].dropna().astype(str)) - set(tier_options))
        selected_areas = st.sidebar.multiselect("Area", area_options, default=area_options)
        selected_systems = st.sidebar.multiselect("System type", system_options, default=system_options)
        selected_tiers = st.sidebar.multiselect("Risk category", tier_options, default=tier_options)
        filtered = households[
            households["area"].isin(selected_areas)
            & households["system_type"].isin(selected_systems)
            & households["tier"].isin(selected_tiers)
        ].copy()
        st.sidebar.caption(f"{len(filtered):,} of {len(households):,} devices selected")
    st.sidebar.caption("Data exports are loaded relative to this app file.")

    if page == "Executive overview":
        show_overview(filtered, area_frame)
    elif page == "Customer risk analysis":
        show_customer_risk(households, filtered)
    elif page == "Location intelligence":
        show_location_intelligence(area_frame, outage_frame)
    elif page == "Product recommendations":
        show_product_recommendations(households, catalogue_frame, params)
    elif page == "Personalized service finder":
        show_personalized_service_finder(households, area_frame, catalogue_frame)
    else:
        show_data_quality(quality_summary, per_unit_quality, households, params)


if __name__ == "__main__":
    main()
