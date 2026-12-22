import pandas as pd, plotly.express as px, streamlit as st

st.set_page_config(page_title="Zippto Night Owl", layout="wide")
st.title("Zippto Night Owl: are night orders making money?")
st.caption("Cleaned, delivered orders since launch (28 Sep to 22 Nov 2026). Times in IST. Night = 00:00 to 04:00.")

@st.cache_data
def load():
    return pd.read_parquet("dashboard_data.parquet")
df = load()

# ---- Filters
st.sidebar.header("Filters")
def pick(label, col, options=None):
    opts = options or sorted(df[col].unique())
    return st.sidebar.multiselect(label, opts, default=opts)
cities = pick("City", "city")
bands = pick("Hour band", "band")
weeks = pick("Week since launch", "week")
groups = pick("Experiment group", "group")
f = df[df.city.isin(cities) & df.band.isin(bands) & df.week.isin(weeks) & df.group.isin(groups)]
if f.empty:
    st.warning("No orders match these filters."); st.stop()

# ---- KPIs
cust = f.groupby("customer_id").size()
k = st.columns(6)
k[0].metric("Orders", f"{len(f):,}")
k[1].metric("GMV", f"₹{f.gmv.sum()/1e7:.2f} cr")
k[2].metric("Avg order value", f"₹{f.gmv.mean():.0f}")
k[3].metric("Margin per order", f"₹{f.margin.mean():.2f}")
k[4].metric("Repeat rate", f"{(cust>=2).mean()*100:.1f}%", help="Customers with 2+ orders in the current selection")
k[5].metric("On-time", f"{f.on_time.mean()*100:.1f}%")

def summary(by):
    g = f.groupby(by).agg(orders=("order_id","count"), gmv=("gmv","sum"), aov=("gmv","mean"),
                          margin_per_order=("margin","mean"), total_margin=("margin","sum"),
                          on_time_pct=("on_time", lambda s: s.mean()*100)).reset_index()
    rc = f.groupby([by,"customer_id"]).size().groupby(by).apply(lambda s: (s>=2).mean()*100).rename("repeat_pct")
    return g.merge(rc, on=by).round(2)

tab1, tab2, tab3, tab4 = st.tabs(["Profit by hour and city", "Experiment", "Trend by week", "Drill-down"])

with tab1:
    c1, c2 = st.columns(2)
    order = ["00-04 (night)","04-08","08-12","12-16","16-20","20-24"]
    b = summary("band"); b["band"] = pd.Categorical(b["band"], order, ordered=True); b = b.sort_values("band"); b["band"] = b["band"].astype(str)
    fig = px.bar(b, x="band", y="margin_per_order", title="Margin per order by hour band (₹)", text="margin_per_order",
                 color="margin_per_order", color_continuous_scale="RdYlGn", color_continuous_midpoint=0)
    fig.update_xaxes(type="category")
    c1.plotly_chart(fig, width="stretch")
    pv = f.pivot_table(index="city", columns="band", values="margin", aggfunc="mean").reindex(columns=[x for x in order if x in f.band.unique()]).round(1)
    fig2 = px.imshow(pv, text_auto=True, aspect="auto", title="Margin per order: city x hour band (₹)",
                     color_continuous_scale="RdYlGn", color_continuous_midpoint=0)
    fig2.update_xaxes(type="category"); fig2.update_yaxes(type="category")
    c2.plotly_chart(fig2, width="stretch")
    st.dataframe(b, hide_index=True, width="stretch")
    st.caption("Night margin includes the ₹2,300 per night-enabled store per night cost, spread over each city-week's night orders.")

with tab2:
    e = summary("group")
    ee = e.copy()
    st.dataframe(ee, hide_index=True, width="stretch")
    c1, c2 = st.columns(2)
    c1.plotly_chart(px.bar(e, x="group", y="margin_per_order", color="group", title="Margin per order by group (₹)"), width="stretch")
    c2.plotly_chart(px.bar(e, x="group", y="orders", color="group", title="Orders by group"), width="stretch")
    st.info("Free delivery group sees ₹0 night delivery fee; control pays ₹25. Orders per user and significance tests are in the report and notebook.")

with tab3:
    w = summary("week")
    c1, c2 = st.columns(2)
    c1.plotly_chart(px.line(w, x="week", y="orders", markers=True, title="Orders by week"), width="stretch")
    c2.plotly_chart(px.line(w, x="week", y="margin_per_order", markers=True, title="Margin per order by week (₹)"), width="stretch")
    wg = f.groupby(["week","group"]).size().reset_index(name="orders")
    st.plotly_chart(px.line(wg, x="week", y="orders", color="group", markers=True, title="Orders by week and experiment group"), width="stretch")

with tab4:
    level = st.radio("Level", ["City", "Store", "Orders"], horizontal=True)
    if level == "City":
        st.dataframe(summary("city"), hide_index=True, width="stretch")
    elif level == "Store":
        st.dataframe(summary("store_id"), hide_index=True, width="stretch")
    else:
        st.dataframe(f.sort_values("created_ist").head(2000), hide_index=True, width="stretch")
        st.caption("First 2,000 orders of the current selection.")
