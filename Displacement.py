# displacement_cost_calculator.py
# ------------------------------------------------------------
# Simple Displacement Cost Calculator for community housing
# ------------------------------------------------------------
# What it estimates (with user-editable assumptions):
# 1) One-time costs avoided by preventing displacement
#    - Relocation/moving costs
#    - Income/productivity loss during disruption
# 2) Recurring annual costs avoided
#    - Rent gap (market - affordable)
#    - Local GDP retained from higher disposable income
#    - Social capital value (volunteering, cohesion, youth outcomes), with decay
# 3) Present value over a time horizon with a chosen discount rate
#
# Outputs:
# - Key metrics (households retained, PV of avoided costs, breakdown)
# - Annual cash flow table (CSV download)
# - Charts (Annual avoided costs; PV breakdown)
#
# No external data required. Uses only Streamlit + NumPy + Pandas + Matplotlib.

import io
import numpy as np
import pandas as pd
import streamlit as st
import matplotlib.pyplot as plt

st.set_page_config(page_title="Displacement Cost Calculator", layout="wide")
st.title("🏠 Displacement Cost Calculator")

st.caption(
    "Estimate one-time and recurring costs **avoided** when households remain rooted in place. "
    "All results are based on simple, transparent assumptions you can adjust in the sidebar."
)

# ----------------------------
# Sidebar inputs
# ----------------------------
with st.sidebar:
    st.header("Population & Retention")
    n_households = st.number_input("Total at-risk households", min_value=1, value=50, step=1)
    retain_pct = st.slider("Households kept rooted (%)", 0, 100, 80, 1)
    households_retained = int(round(n_households * retain_pct / 100))

    st.header("One-time displacement costs (per household)")
    relocation_cost = st.number_input("Relocation & setup cost ($ one-time)", min_value=0, value=3500, step=100)
    months_productivity_loss = st.slider("Income loss during disruption (months)", 0, 12, 1, 1)
    monthly_income = st.number_input("Avg monthly income potentially disrupted ($)", min_value=0, value=3200, step=100)

    st.header("Recurring affordability (per household)")
    rent_gap = st.number_input("Monthly rent gap: market − affordable ($)", min_value=0, value=450, step=25)
    local_spend_share = st.slider("Share of rent savings spent locally (%)", 0, 100, 60, 5)

    st.header("Social capital value (per household)")
    social_capital_annual = st.number_input("Annual social value ($/yr)", min_value=0, value=600, step=50,
                                            help="Proxy for cohesion, volunteering, youth outcomes, etc.")
    social_decay = st.slider("Social value annual decay (%)", 0, 50, 10, 1)

    st.header("Horizon & Discounting")
    years = st.slider("Time horizon (years)", 1, 30, 10, 1)
    discount_rate = st.slider("Discount rate (% per year)", 0.0, 10.0, 3.0, 0.1)

# ----------------------------
# Core calculations
# ----------------------------
r = discount_rate / 100.0
spend_share = local_spend_share / 100.0
decay = social_decay / 100.0

# Per-household components
one_time_relocation = relocation_cost
one_time_income_loss = months_productivity_loss * monthly_income

annual_rent_gap = rent_gap * 12.0
annual_local_gdp_retained = annual_rent_gap * spend_share

# Time series (year 1..years)
t = np.arange(1, years + 1)
discount_factors = 1.0 / ((1.0 + r) ** t)

# Social capital decays each year
social_series = np.array([social_capital_annual * ((1.0 - decay) ** (k - 1)) for k in t])

# Annual avoided costs per HH
annual_per_hh = annual_rent_gap + annual_local_gdp_retained + social_series

# PV per household of annual series
pv_annual_per_hh = (annual_per_hh * discount_factors).sum()

# PV per household of one-time items (treated as year 0)
pv_one_time_per_hh = one_time_relocation + one_time_income_loss

# Aggregate results (for households retained)
pv_total = (pv_one_time_per_hh + pv_annual_per_hh) * households_retained

# Component breakdown PV (aggregate)
pv_relocation = one_time_relocation * households_retained
pv_income_loss = one_time_income_loss * households_retained
pv_rent_gap = (annual_rent_gap * discount_factors).sum() * households_retained
pv_local_gdp = (annual_local_gdp_retained * discount_factors).sum() * households_retained
pv_social = (social_series * discount_factors).sum() * households_retained

# Annual table (aggregate)
annual_table = pd.DataFrame({
    "Year": t,
    "Avoided Rent Gap ($)": np.full_like(t, annual_rent_gap, dtype=float) * households_retained,
    "Local GDP Retained ($)": np.full_like(t, annual_local_gdp_retained, dtype=float) * households_retained,
    "Social Value ($)": social_series * households_retained,
})
annual_table["Total Annual Avoided ($)"] = (
    annual_table["Avoided Rent Gap ($)"]
    + annual_table["Local GDP Retained ($)"]
    + annual_table["Social Value ($)"]
)
annual_table["Discount Factor"] = discount_factors
annual_table["Present Value of Annual ($)"] = annual_table["Total Annual Avoided ($)"] * discount_factors

# ----------------------------
# Top metrics
# ----------------------------
st.subheader("Key Metrics (Present Value)")

col1, col2, col3, col4 = st.columns(4)
col1.metric("Households retained", f"{households_retained:,}", help="= at-risk households × retention %")
col2.metric("PV — One-time avoided ($)", f"{(pv_relocation + pv_income_loss):,.0f}")
col3.metric("PV — Annual avoided ($)", f"{(pv_rent_gap + pv_local_gdp + pv_social):,.0f}")
col4.metric("PV — Total avoided cost ($)", f"{pv_total:,.0f}")

st.caption(
    "PV aggregates include: relocation, income disruption (one-time), rent-gap savings, local GDP retained from increased "
    "disposable income, and social value (with decay)."
)

# ----------------------------
# Charts
# ----------------------------
st.markdown("### Visuals")

c1, c2 = st.columns((1, 1))

with c1:
    st.write("**Annual avoided costs (aggregate)**")
    fig1, ax1 = plt.subplots(figsize=(7, 4))
    ax1.plot(annual_table["Year"], annual_table["Total Annual Avoided ($)"], linewidth=2)
    ax1.set_xlabel("Year")
    ax1.set_ylabel("$/year")
    ax1.set_title("Annual avoided costs (all retained households)")
    ax1.grid(True, alpha=0.3)
    st.pyplot(fig1)

with c2:
    st.write("**Present value breakdown (aggregate)**")
    pv_labels = ["Relocation", "Income Loss", "Rent Gap", "Local GDP", "Social Value"]
    pv_values = [pv_relocation, pv_income_loss, pv_rent_gap, pv_local_gdp, pv_social]
    fig2, ax2 = plt.subplots(figsize=(7, 4))
    ax2.bar(pv_labels, pv_values)
    ax2.set_ylabel("Present Value ($)")
    ax2.set_title("PV of avoided costs by component")
    for i, v in enumerate(pv_values):
        ax2.text(i, v, f"{v:,.0f}", ha="center", va="bottom", fontsize=9, rotation=0)
    st.pyplot(fig2)

# ----------------------------
# Details & downloads
# ----------------------------
with st.expander("See annual table & download"):
    st.dataframe(annual_table.style.format({
        "Avoided Rent Gap ($)": "{:,.0f}",
        "Local GDP Retained ($)": "{:,.0f}",
        "Social Value ($)": "{:,.0f}",
        "Total Annual Avoided ($)": "{:,.0f}",
        "Discount Factor": "{:.3f}",
        "Present Value of Annual ($)": "{:,.0f}",
    }), use_container_width=True)

    # Add a first row for one-time items (year 0) for export clarity
    export_df = pd.concat([
        pd.DataFrame({
            "Year": [0],
            "Avoided Rent Gap ($)": [0],
            "Local GDP Retained ($)": [0],
            "Social Value ($)": [0],
            "Total Annual Avoided ($)": [0],
            "Discount Factor": [1.0],
            "Present Value of Annual ($)": [0],
            "One-time: Relocation ($)": [pv_relocation],
            "One-time: Income Loss ($)": [pv_income_loss],
        }),
        annual_table.assign(**{
            "One-time: Relocation ($)": 0,
            "One-time: Income Loss ($)": 0
        })
    ], ignore_index=True)

    csv_bytes = export_df.to_csv(index=False).encode("utf-8")
    st.download_button(
        "Download CSV (annual cash flows + one-time items)",
        data=csv_bytes,
        file_name="displacement_cost_results.csv",
        mime="text/csv"
    )

# ----------------------------
# Assumptions panel
# ----------------------------
with st.expander("Assumptions & Notes"):
    st.markdown("""
- **Rent gap** is the difference between market and affordable rent; savings improve household disposable income.
- **Local GDP retained** assumes a share of rent savings is spent locally (multiplier not applied here; conservative).
- **Productivity/income loss** represents short-term disruption during a move (job search, missed shifts, childcare changes).
- **Social value** is a proxy for cohesion, volunteering, youth outcomes, reduced service use, etc., and **decays** annually.
- All **annual flows** are discounted to present value using the selected **discount rate**.
- This is a **simple, transparent model** meant for exploratory scenario analysis and presentation.
""")

st.success("Ready to share: adjust inputs in the sidebar, then export the CSV and screenshot the charts for your brief/presentation.")
