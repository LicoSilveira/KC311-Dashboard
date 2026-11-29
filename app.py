"""Kansas City 311 pothole dashboard.   Run:  streamlit run app.py"""
import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

DATA = Path(__file__).parent / "data"
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
TYPES = {"pothole": "Pothole", "street_maintenance": "Street maintenance", "bridge": "Bridge"}

st.set_page_config(page_title="KC 311 Potholes", layout="wide")


@st.cache_data
def load_requests():
    d = pd.read_csv(DATA / "requests_min.csv.gz")
    d["type"] = d["issue_type_clean"].map(TYPES)
    return d


def load_json(name):
    path = DATA / name
    return json.loads(path.read_text()) if path.exists() else None


def show(fig):
    st.plotly_chart(fig, width="stretch")


def filters(d):
    years = st.sidebar.multiselect("Year", sorted(d["year"].unique()), default=sorted(d["year"].unique()))
    types = st.sidebar.multiselect("Issue type", list(TYPES.values()), default=list(TYPES.values()))
    out = d[d["year"].isin(years) & d["type"].isin(types)]
    if out.empty:
        st.warning("Select at least one year and one issue type.")
        st.stop()
    st.sidebar.caption("Data: Jan 1, 2022 to Oct 18, 2026. 2026 is a partial year.")
    return out


def page_project():
    d = load_requests()
    st.title("Data-Driven Public Service Management in Kansas City")
    st.write("Operational efficiency, geographic equity and resource prioritization in 311 pothole "
             "and street maintenance requests.")
    c = st.columns(4)
    c[0].metric("Requests", f"{len(d):,}")
    c[1].metric("Status: resolved", f"{(d.status_clean == 'resolved').mean():.1%}")
    c[2].metric("Median days to resolve", f"{d.days.median():.1f}")
    c[3].metric("Resolved ≤ 30 days (all requests)", f"{d.within_30.mean():.1%}")
    st.subheader("Study questions")
    st.markdown("""
1. How do request volume and resolution time change over time and by issue type?
2. How do volume and performance vary across census tracts?
3. Is tract median household income associated with resolution performance?
4. Can request characteristics predict resolution within 30 days?
""")
    st.subheader("Data and methods")
    st.markdown("""
- **Sources:** Kansas City Open Data (311) and U.S. Census Bureau (ACS and TIGER/Line tracts).
- **Methods:** descriptive analysis, spatial join, statistical tests, logistic regression and random forest.
- **Duration rule:** the resolved date has no time of day. Same-day repairs that looked negative are set
  to 0 days, for resolved requests only. Canceled requests are not counted as completed repairs.
""")


def page_demand():
    st.title("Demand")
    d = filters(load_requests())
    st.metric("Requests in selection", f"{len(d):,}")
    yearly = d.groupby("year").size().reset_index(name="Requests")
    yearly["Year"] = yearly.year.astype(str).replace("2026", "2026 (to Oct 18)")
    show(px.bar(yearly, x="Year", y="Requests", title="Requests by year", text_auto=","))
    monthly = d.groupby(["year", "month"]).size().reset_index(name="Requests")
    monthly["Month"] = monthly.month.map(lambda m: MONTHS[m - 1])
    monthly["Year"] = monthly.year.astype(str)
    show(px.line(monthly, x="Month", y="Requests", color="Year", markers=True,
                 category_orders={"Month": MONTHS}, title="Requests by month (October 2026 is partial)"))
    weekday = d.day_of_week.value_counts().reindex(DAYS, fill_value=0).reset_index()
    weekday.columns = ["Day", "Requests"]
    show(px.bar(weekday, x="Day", y="Requests", title="Total requests by day of week"))

    with st.expander("Simple reference for November and December 2026"):
        hist = load_requests().query("year < 2026 and month >= 11")
        avg = hist.groupby(["year", "month"]).size().groupby("month").mean()
        c = st.columns(2)
        c[0].metric("November (2022–2025 average)", f"{avg[11]:,.0f}")
        c[1].metric("December (2022–2025 average)", f"{avg[12]:,.0f}")
        st.caption("All issue types; sidebar filters do not apply. This is a historical average, "
                   "not a validated forecast.")


def page_performance():
    st.title("Resolution performance")
    d = filters(load_requests())
    basis = st.radio("Who counts in the ≤ 30 days percentage?",
                     ["All requests", "All except canceled", "Resolved with valid duration"], horizontal=True)
    base = {"All requests": d, "All except canceled": d[d.status_clean != "canceled"],
            "Resolved with valid duration": d[d.days.notna()]}[basis]
    valid = d[d.days.notna()]
    c = st.columns(3)
    c[0].metric("Resolved ≤ 30 days", f"{base.within_30.mean():.1%}" if len(base) else "n/a")
    c[1].metric("Median days", f"{valid.days.median():.1f}" if len(valid) else "n/a")
    c[2].metric("90th percentile (days)", f"{valid.days.quantile(.9):.1f}" if len(valid) else "n/a")
    st.caption("Days use resolved requests only. Requests opened shortly before the data cutoff "
               "had less than 30 days to be resolved.")

    status = d.status_clean.value_counts().reset_index()
    status.columns = ["Status", "Requests"]
    show(px.bar(status, x="Status", y="Requests", title="Request status", text_auto=","))
    if len(base):
        rate = base.groupby("year").within_30.mean().mul(100).reset_index()
        rate["year"] = rate.year.astype(str)
        show(px.bar(rate, x="year", y="within_30", text_auto=".1f", range_y=[0, 100],
                    title=f"% resolved ≤ 30 days by year ({basis.lower()})",
                    labels={"year": "Year", "within_30": "%"}))
    if len(valid):
        show(px.histogram(valid[valid.days <= 200], x="days", nbins=50, title="Days to resolve (0–200 shown)",
                          labels={"days": "Days"}))
        st.caption(f"{(valid.days > 200).sum():,} resolved requests took more than 200 days.")
        table = valid.groupby("type").days.agg(Requests="size", Median="median", Mean="mean").round(1)
        st.dataframe(table.rename_axis("Issue type"))


def page_map():
    st.title("Geographic analysis")
    metrics_file, shapes = DATA / "tract_metrics.csv", load_json("tracts.geojson")
    if not metrics_file.exists() or shapes is None:
        st.info("Census tract map pending: the tract files are incomplete (see README). "
                "Below is a preliminary view by approximate area.")
        g = pd.read_csv(DATA / "grid_metrics.csv")
        names = {"requests": "Request volume", "pct_30_all": "% resolved ≤ 30 days (all requests)",
                 "median_days": "Median days to resolve"}
        metric = st.selectbox("Map metric", list(names), format_func=names.get)
        show(px.scatter_map(g, lat="lat", lon="lon", color=metric, size="requests", size_max=16,
                            hover_data={k: True for k in names}, labels=names, zoom=9.3,
                            color_continuous_scale="Viridis", center={"lat": 39.09, "lon": -94.56},
                            map_style="carto-positron", height=650))
        st.caption("Each circle groups an area of about 2 km (size = request volume). Areas with fewer than "
                   "20 requests are hidden. These are not census tracts or neighborhoods.")
        return
    t = pd.read_csv(metrics_file, dtype={"GEOID": str})
    options = {"requests": "Request volume", "pct_30_all": "% resolved ≤ 30 days (all requests)",
               "median_days": "Median days to resolve", "requests_per_1000": "Requests per 1,000 residents",
               "median_income": "Median household income (ACS 2024)"}
    options = {k: v for k, v in options.items() if k in t}
    metric = st.selectbox("Map metric", list(options), format_func=options.get)
    fig = px.choropleth_map(t.dropna(subset=[metric]), geojson=shapes, locations="GEOID",
                            featureidkey="properties.GEOID", color=metric, hover_data=list(options),
                            color_continuous_scale="Viridis", labels=options, zoom=9,
                            center={"lat": 39.09, "lon": -94.56}, opacity=0.75,
                            map_style="carto-positron", height=650)
    show(fig)
    st.caption("Rates and medians are hidden for tracts with fewer than 20 requests. Tracts without data "
               "are not colored. Per-resident rates can be very high where few people live.")


def page_income():
    st.title("Income and equity")
    res = load_json("income.json")
    if res is None:
        st.info("Corrected income results are not available yet: the tract attribute file "
                "(.dbf) is required to link requests to ACS 2024 income.")
        st.warning("The earlier Unit 5 income results were computed before the duration correction. "
                   "They are not shown here as current findings.")
        return
    adj = res["adjusted"]
    st.subheader("Adjusted model: resolved requests only")
    st.write(f"With controls for issue type, location type and time (n = {adj['n']:,}): odds ratio per +$10k = "
             f"**{adj['or']:.3f}** (95% CI {adj['low']:.3f}–{adj['high']:.3f}, p = {adj['p']:.3f}). "
             f"Average effect: **{adj['ame_pp']:+.2f} percentage points** per +$10k "
             f"(90% CI {adj['ci90'][0]:+.2f} to {adj['ci90'][1]:+.2f}).")
    st.caption("The interval is inside the ±1 point per $10k margin chosen for the equivalence test. "
               "That conclusion depends on the chosen margin; over large income gaps a small effect adds up.")
    st.subheader("Does the answer depend on who is counted?")
    name = st.radio("Scenario", list(res["scenarios"]), horizontal=True)
    s = res["scenarios"][name]
    c = st.columns(3)
    c[0].metric("Odds ratio per +$10k income", f"{s['or']:.3f}")
    c[1].metric("95% CI", f"{s['low']:.3f} – {s['high']:.3f}")
    c[2].metric("p-value", "< 0.001" if s["p"] < .001 else f"{s['p']:.3f}")
    st.caption(f"Unadjusted logistic regression, standard errors clustered by tract, n = {s['n']:,}. "
               "Below 1 means lower odds of resolution within 30 days in higher-income tracts.")
    q = pd.DataFrame({"Income quartile": list(s["by_quartile"]), "%": list(s["by_quartile"].values())})
    show(px.bar(q, x="Income quartile", y="%", range_y=[0, 100], text_auto=".1f",
                title="% resolved ≤ 30 days (each request counts once)"))
    st.subheader("Status mix by income quartile (%)")
    st.dataframe(pd.DataFrame(res["status_mix"]).set_index("quartile").round(1))
    sp = res["spearman"]
    st.write(f"Tract level, resolved only: Spearman rho = {sp['rho']:+.3f}, p = {sp['p']:.3f}, "
             f"{sp['tracts']} tracts.")
    st.warning("These are associations between neighborhoods and outcomes, not proof of causes "
               "or of unequal treatment.")


def page_models():
    st.title("Predictive models")
    res = load_json("models.json")
    st.write("Target: resolved within 30 days. Training and testing use resolved requests with valid "
             f"features (n = {res['n_rows']:,}; random 25% test set of {res['n_test']:,}).")
    name = st.selectbox("Model", list(res["models"]), index=1)
    m = res["models"][name]
    c = st.columns(5)
    for col, (label, key) in zip(c, [("Accuracy", "accuracy"), ("Precision (≤30d)", "precision"),
                                     ("Recall (≤30d)", "recall"), ("F1 (≤30d)", "f1"), ("ROC AUC", "auc")]):
        col.metric(label, f"{m[key]:.3f}")
    st.warning(f"Always predicting '≤ 30 days' gives {res['baseline_accuracy']:.1%} accuracy, higher than "
               f"this model's {m['accuracy']:.1%}. The model does find {m['recall_slow']:.1%} of the slow "
               f"cases (the fixed guess finds none), but only {m['precision_slow']:.1%} of its "
               "'> 30 days' predictions are correct. It is a class prototype, not a decision tool.")
    labels = ["> 30 days", "≤ 30 days"]
    show(px.imshow(m["confusion"], x=labels, y=labels, text_auto=True, color_continuous_scale="Blues",
                   labels={"x": "Predicted", "y": "Actual"}, title=f"Confusion matrix: {name}"))
    table = pd.DataFrame(res["models"]).T[["accuracy", "precision", "recall", "f1", "recall_slow", "auc"]]
    st.dataframe(table.astype(float).round(3))
    imp = pd.Series(res["importance"]).sort_values()
    show(px.bar(x=imp.values, y=imp.index, orientation="h", height=500,
                title="Feature importance: Random Forest (balanced)",
                labels={"x": "Importance", "y": "Feature"}))
    st.caption("Impurity-based importance shows what the model uses, not what causes delays. A random split "
               "does not test performance on future periods.")


def page_conclusions():
    st.title("Conclusions, limitations and implications")
    d = load_requests()
    valid = d.days.dropna()
    st.subheader("What the data show")
    st.markdown(f"""
- Half of the resolved requests were closed within **{valid.median():.1f} days**, but 10% took more than
  **{valid.quantile(.9):.1f} days**.
- **{d.within_30.mean():.1%}** of all requests were resolved within 30 days;
  **{(d.status_clean == 'canceled').mean():.1%}** were canceled.
- Median resolution time differs by issue type (see Resolution performance).
- The models separate slow and fast cases only moderately.
""")
    if load_json("income.json") is None:
        st.markdown("- Geographic and income conclusions are **pending** the corrected rerun.")
    else:
        res = load_json("income.json")
        s, mix = res["scenarios"], pd.DataFrame(res["status_mix"]).set_index("quartile")
        q = lambda k, i: list(s[k]["by_quartile"].values())[i]
        st.markdown(f"""
- Counting **all requests**, the share resolved within 30 days goes from **{q('All requests', 0):.1f}%**
  (lowest income quartile) to **{q('All requests', 3):.1f}%** (highest).
- **Without canceled** requests, it goes from **{q('Resolved + open (no canceled)', 0):.1f}%** to
  **{q('Resolved + open (no canceled)', 3):.1f}%**.
- Cancellations rise from **{mix['canceled'].iloc[0]:.1f}%** to **{mix['canceled'].iloc[-1]:.1f}%**. Most of the
  gap seen with all requests is linked to cancellations. The data used here do not say why.
""")
    st.subheader("Limitations")
    st.markdown("""
- 311 data record **reported** problems. Reporting habits can differ between neighborhoods.
- The resolved date has no time of day, so durations are approximate.
- Canceled and open requests have no completed repair time; excluding them can bias comparisons.
- 2026 is a partial year, and recent requests had less time to be resolved.
- Income is measured for the census tract, not for the person who made the request.
- Results are associations, not causal effects.
""")
    st.subheader("Implications")
    st.markdown("""
- Monitor the slowest cases (90th percentile), not only the average or median.
- Record why requests are canceled and the exact resolution time.
- Review models over time and with local knowledge before any operational use.
""")


PAGES = {"1. Project": page_project, "2. Demand": page_demand, "3. Resolution performance": page_performance,
         "4. Map": page_map, "5. Income and equity": page_income, "6. Models": page_models,
         "7. Conclusions": page_conclusions}
choice = st.sidebar.radio("Page", list(PAGES))
PAGES[choice]()
