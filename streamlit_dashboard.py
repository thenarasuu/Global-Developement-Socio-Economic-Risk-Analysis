"""
Global Development & Socio-Economic Risk Segmentation - Streamlit Dashboard
Run: streamlit run streamlit_dashboard.py
     (run generate_data.py and analysis_pipeline.py first)
"""

import os
import sqlite3

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# -- DB path relative to this script --
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH    = os.path.join(SCRIPT_DIR, "country_stats.db")

st.set_page_config(
    page_title="Global Socio-Economic Risk Dashboard",
    page_icon="--",
    layout="wide",
    initial_sidebar_state="expanded",
)

SEGMENT_COLORS = {
    "Developed Nation":    "#22d3ee",
    "Emerging Economy":    "#a78bfa",
    "High Risk Country":   "#f87171",
    "High Inflation Risk": "#fbbf24",
    "Health Critical":     "#fb923c",
    "Low GDP Trap":        "#f472b6",
    "Other":               "#94a3b8",
}

DARK_BG    = "#0f172a"
PANEL_BG   = "#1e293b"
TEXT_LIGHT = "#f1f5f9"

st.markdown("""
<style>
[data-testid="stAppViewContainer"] { background-color: #0f172a; color: #f1f5f9; }
[data-testid="stSidebar"]          { background-color: #1e293b; }
[data-testid="stSidebar"] *        { color: #cbd5e1 !important; }
h1,h2,h3,h4                       { color: #f8fafc !important; }
.kpi-card {
    background: #1e293b; border: 1px solid #334155;
    border-radius: 12px; padding: 18px 20px; text-align: center;
}
.kpi-value { font-size: 2rem; font-weight: 700; color: #22d3ee; }
.kpi-label { font-size: 0.85rem; color: #94a3b8; margin-top: 4px; }
.section-title {
    font-size: 1.1rem; font-weight: 600; color: #e2e8f0;
    border-bottom: 1px solid #334155; padding-bottom: 6px; margin-bottom: 10px;
}
</style>
""", unsafe_allow_html=True)

# -- DB helpers --
@st.cache_resource
def get_conn():
    if not os.path.exists(DB_PATH):
        st.error(
            "Database not found: " + DB_PATH + "\n\n"
            "Please run these commands first:\n"
            "  python generate_data.py\n"
            "  python analysis_pipeline.py"
        )
        st.stop()
    return sqlite3.connect(DB_PATH, check_same_thread=False)

def query(sql, params=()):
    return pd.read_sql_query(sql, get_conn(), params=params)

def load_filtered(segment, inc_lo, inc_hi, inf_lo, inf_hi, max_fer):
    seg_clause = "AND segment = ?" if segment != "All" else ""
    seg_param  = (segment,) if segment != "All" else ()
    sql = """
        SELECT * FROM country_stats
        WHERE income    BETWEEN ? AND ?
          AND inflation BETWEEN ? AND ?
          AND total_fer <= ?
          {}
        ORDER BY child_mort DESC
    """.format(seg_clause)
    return query(sql, (inc_lo, inc_hi, inf_lo, inf_hi, max_fer) + seg_param)

# -- Plotly dark layout helper --
def dark_layout(fig, height=420):
    fig.update_layout(
        paper_bgcolor=PANEL_BG, plot_bgcolor=DARK_BG,
        font=dict(color="#94a3b8"), height=height,
        margin=dict(l=40, r=20, t=50, b=40),
        legend=dict(bgcolor=PANEL_BG, bordercolor="#334155", font=dict(size=10)),
    )
    fig.update_xaxes(gridcolor="#334155", zerolinecolor="#334155")
    fig.update_yaxes(gridcolor="#334155", zerolinecolor="#334155")
    return fig

def kpi_card(label, value, color="#22d3ee"):
    return (
        '<div class="kpi-card">'
        '<div class="kpi-value" style="color:{}">{}</div>'
        '<div class="kpi-label">{}</div>'
        '</div>'
    ).format(color, value, label)

# -- Sidebar --
def sidebar_filters():
    st.sidebar.title("Global Risk Dashboard")
    st.sidebar.markdown("---")
    st.sidebar.markdown("### Filters")

    segs      = ["All"] + query("SELECT DISTINCT segment FROM country_stats ORDER BY segment")["segment"].tolist()
    segment   = st.sidebar.selectbox("Segment", segs)

    inc_min, inc_max = query("SELECT MIN(income), MAX(income) FROM country_stats").iloc[0]
    inc_lo, inc_hi   = st.sidebar.slider("Income Range (USD)",
                                          int(inc_min), int(inc_max),
                                          (int(inc_min), int(inc_max)), step=500)

    inf_max        = float(query("SELECT MAX(inflation) FROM country_stats").iloc[0, 0])
    inf_lo, inf_hi = st.sidebar.slider("Inflation Range (%)", 0.0, inf_max,
                                        (0.0, inf_max), step=0.5)

    fer_max = float(query("SELECT MAX(total_fer) FROM country_stats").iloc[0, 0])
    max_fer = st.sidebar.slider("Max Fertility Rate", 1.0, fer_max, fer_max, step=0.1)

    df_filt = load_filtered(segment, inc_lo, inc_hi, inf_lo, inf_hi, max_fer)
    st.sidebar.markdown("---")
    st.sidebar.markdown("**Countries in view: {} / {}**".format(
        len(df_filt), query("SELECT COUNT(*) FROM country_stats").iloc[0, 0]))
    return df_filt, segment

# -- PAGE 1: Global Overview --
def page_global_overview(df):
    st.title("Global Overview")
    k1, k2, k3, k4, k5 = st.columns(5)
    for col, label, val, color in [
        (k1, "Avg Income (USD)",    "${:,.0f}".format(df["income"].mean()),       "#22d3ee"),
        (k2, "Avg Life Expectancy", "{:.1f} yr".format(df["life_expec"].mean()),  "#34d399"),
        (k3, "Avg Child Mortality", "{:.1f}".format(df["child_mort"].mean()),     "#f87171"),
        (k4, "High-Risk Countries", str(int((df["segment"]=="High Risk Country").sum())), "#fbbf24"),
        (k5, "Countries in View",   str(len(df)),                                 "#a78bfa"),
    ]:
        with col:
            st.markdown(kpi_card(label, val, color), unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)
    c_left, c_right = st.columns([1.1, 0.9])

    with c_left:
        st.markdown('<div class="section-title">Country Segment Map</div>', unsafe_allow_html=True)
        fig_map = px.scatter_geo(
            df, locations="country", locationmode="country names",
            color="segment", size="child_mort", size_max=30,
            hover_name="country",
            hover_data={"income": True, "life_expec": True, "child_mort": True},
            color_discrete_map=SEGMENT_COLORS, projection="natural earth",
        )
        fig_map.update_layout(
            paper_bgcolor=PANEL_BG, height=420,
            geo=dict(bgcolor=DARK_BG, showframe=False, showcoastlines=True,
                     coastlinecolor="#334155", showland=True, landcolor="#1e293b",
                     showocean=True, oceancolor="#0f172a",
                     showcountries=True, countrycolor="#334155"),
            legend=dict(bgcolor=PANEL_BG, font=dict(size=9, color="#94a3b8")),
            margin=dict(l=0, r=0, t=30, b=0),
            title=dict(text="Segments (bubble = child mortality)",
                       font=dict(color=TEXT_LIGHT, size=13)),
            font=dict(color="#94a3b8"),
        )
        st.plotly_chart(fig_map, use_container_width=True)

    with c_right:
        st.markdown('<div class="section-title">Income vs Life Expectancy</div>', unsafe_allow_html=True)
        fig = px.scatter(df, x="income", y="life_expec", color="segment",
                         size="child_mort", size_max=22, hover_name="country",
                         color_discrete_map=SEGMENT_COLORS,
                         trendline="ols", trendline_scope="overall",
                         trendline_color_override="#fbbf24",
                         labels={"income":"Income (USD)","life_expec":"Life Expectancy"})
        dark_layout(fig, height=420)
        st.plotly_chart(fig, use_container_width=True)

    st.markdown('<div class="section-title">Top 20 Countries by Development Index</div>', unsafe_allow_html=True)
    top = (df.sort_values("development_index", ascending=False)
             .head(20)[["country","segment","development_index",
                         "income","life_expec","child_mort","gdpp"]]
             .reset_index(drop=True))
    top.index += 1
    st.dataframe(
        top.style
           .background_gradient(subset=["development_index"], cmap="Blues")
           .format({"development_index":"{:.0f}","income":"{:,.0f}",
                    "life_expec":"{:.1f}","child_mort":"{:.1f}","gdpp":"{:,.0f}"}),
        use_container_width=True
    )

# -- PAGE 2: Health & Economic Risk --
def page_health_economic(df):
    st.title("Health & Economic Risk")
    left, right = st.columns(2)

    with left:
        st.markdown('<div class="section-title">Child Mortality by Country (Top 25)</div>', unsafe_allow_html=True)
        top_mort = df.nlargest(25, "child_mort")
        fig = px.bar(top_mort.sort_values("child_mort"), x="child_mort", y="country",
                     color="segment", color_discrete_map=SEGMENT_COLORS, orientation="h",
                     labels={"child_mort":"Child Mortality (per 1000)","country":""})
        dark_layout(fig, height=550)
        st.plotly_chart(fig, use_container_width=True)

    with right:
        st.markdown('<div class="section-title">Health Expenditure vs Child Mortality</div>', unsafe_allow_html=True)
        fig = px.scatter(df, x="health", y="child_mort", color="segment",
                         size="income", size_max=20, hover_name="country",
                         color_discrete_map=SEGMENT_COLORS,
                         trendline="lowess", trendline_color_override="#fbbf24",
                         labels={"health":"Health Exp (% GDP)","child_mort":"Child Mortality"})
        dark_layout(fig, height=550)
        st.plotly_chart(fig, use_container_width=True)

    r2l, r2r = st.columns(2)
    with r2l:
        st.markdown('<div class="section-title">Inflation Risk (Top 20)</div>', unsafe_allow_html=True)
        fig = px.bar(df.nlargest(20,"inflation").sort_values("inflation"),
                     x="inflation", y="country", color="inflation",
                     color_continuous_scale="Reds", orientation="h",
                     labels={"inflation":"Inflation (%)","country":""},
                     hover_data={"gdpp":True,"segment":True})
        dark_layout(fig, height=480)
        fig.update_coloraxes(showscale=False)
        st.plotly_chart(fig, use_container_width=True)

    with r2r:
        st.markdown('<div class="section-title">Fertility Rate vs GDP per Capita</div>', unsafe_allow_html=True)
        fig = px.scatter(df, x="gdpp", y="total_fer", color="segment",
                         size="child_mort", size_max=22, hover_name="country",
                         color_discrete_map=SEGMENT_COLORS,
                         trendline="lowess", trendline_color_override="#fbbf24",
                         labels={"gdpp":"GDP per Capita (USD)","total_fer":"Fertility Rate"})
        dark_layout(fig, height=480)
        st.plotly_chart(fig, use_container_width=True)

    st.markdown('<div class="section-title">Aid Priority Ranking</div>', unsafe_allow_html=True)
    aid = (df.assign(aid_score=lambda d:
                     d["child_mort"]*1.5
                     + (100 - d["life_expec"])*1.0
                     + np.where(d["income"] < 2000, 50, 0)
                     + np.where(d["health"] < 4, 30, 0)
                     + d["inflation"]*0.3)
             .sort_values("aid_score", ascending=False)
             .head(20)[["country","segment","aid_score","child_mort",
                         "income","life_expec","health"]]
             .reset_index(drop=True))
    aid.index += 1
    st.dataframe(
        aid.style
           .background_gradient(subset=["aid_score"], cmap="Reds")
           .format({"aid_score":"{:.1f}","child_mort":"{:.1f}",
                    "income":"{:,.0f}","life_expec":"{:.1f}","health":"{:.1f}"}),
        use_container_width=True
    )

# -- PAGE 3: Segmentation Insights --
def page_segmentation(df):
    st.title("Segmentation Insights")
    seg_stats = (df.groupby("segment")
                   .agg(count=("country","count"),
                        avg_income=("income","mean"),
                        avg_gdpp=("gdpp","mean"),
                        avg_life_expec=("life_expec","mean"),
                        avg_child_mort=("child_mort","mean"),
                        avg_fertility=("total_fer","mean"),
                        avg_inflation=("inflation","mean"))
                   .reset_index()
                   .sort_values("avg_income", ascending=False))

    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown('<div class="section-title">Segment Distribution</div>', unsafe_allow_html=True)
        fig = px.pie(seg_stats, names="segment", values="count",
                     color="segment", color_discrete_map=SEGMENT_COLORS, hole=0.45)
        fig.update_traces(textfont_color="#f8fafc", textinfo="label+percent")
        fig.update_layout(paper_bgcolor=PANEL_BG, height=350,
                          margin=dict(l=10,r=10,t=30,b=10), showlegend=False,
                          font=dict(color="#94a3b8"))
        st.plotly_chart(fig, use_container_width=True)

    with c2:
        st.markdown('<div class="section-title">Avg Income by Segment</div>', unsafe_allow_html=True)
        s = seg_stats.sort_values("avg_income")
        fig = px.bar(s, x="avg_income", y="segment", color="segment",
                     color_discrete_map=SEGMENT_COLORS, orientation="h",
                     text=s["avg_income"].apply(lambda x: "${:,.0f}".format(x)),
                     labels={"avg_income":"Avg Income (USD)","segment":""})
        fig.update_traces(textposition="outside", textfont_color="#f8fafc")
        dark_layout(fig, height=350)
        st.plotly_chart(fig, use_container_width=True)

    with c3:
        st.markdown('<div class="section-title">Avg GDP per Capita by Segment</div>', unsafe_allow_html=True)
        s = seg_stats.sort_values("avg_gdpp")
        fig = px.bar(s, x="avg_gdpp", y="segment", color="segment",
                     color_discrete_map=SEGMENT_COLORS, orientation="h",
                     text=s["avg_gdpp"].apply(lambda x: "${:,.0f}".format(x)),
                     labels={"avg_gdpp":"Avg GDP/Cap (USD)","segment":""})
        fig.update_traces(textposition="outside", textfont_color="#f8fafc")
        dark_layout(fig, height=350)
        st.plotly_chart(fig, use_container_width=True)

    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown('<div class="section-title">Segment KPI Radar Comparison</div>', unsafe_allow_html=True)
    metrics = ["avg_income","avg_gdpp","avg_life_expec","avg_child_mort","avg_fertility","avg_inflation"]
    labels  = ["Income","GDP/Cap","Life Expec","Child Mort","Fertility","Inflation"]

    def norm(s):
        mn, mx = s.min(), s.max()
        return (s - mn) / (mx - mn + 1e-9)

    fig_radar = go.Figure()
    for _, row in seg_stats.iterrows():
        vals = []
        for m in metrics:
            idx = seg_stats.index[seg_stats["segment"] == row["segment"]][0]
            v   = norm(seg_stats[m])[idx]
            if m in ("avg_child_mort","avg_fertility","avg_inflation"):
                v = 1 - v
            vals.append(v)
        vals += [vals[0]]
        fig_radar.add_trace(go.Scatterpolar(
            r=vals, theta=labels + [labels[0]], fill="toself",
            name=row["segment"],
            line=dict(color=SEGMENT_COLORS.get(row["segment"],"#94a3b8"), width=2),
            fillcolor=SEGMENT_COLORS.get(row["segment"],"#94a3b8"),
            opacity=0.25,
        ))
    fig_radar.update_layout(
        polar=dict(bgcolor=DARK_BG,
                   radialaxis=dict(visible=True, range=[0,1], gridcolor="#334155"),
                   angularaxis=dict(gridcolor="#334155", tickfont=dict(color="#94a3b8",size=10))),
        paper_bgcolor=PANEL_BG, height=460,
        legend=dict(bgcolor=PANEL_BG, bordercolor="#334155", font=dict(size=10,color="#94a3b8")),
        font=dict(color="#94a3b8"),
        margin=dict(l=50,r=50,t=30,b=30),
        title=dict(text="Normalized KPI Comparison (Higher = Better Outcome)",
                   font=dict(size=13, color=TEXT_LIGHT)),
    )
    st.plotly_chart(fig_radar, use_container_width=True)

    st.markdown('<div class="section-title">Segment KPI Summary Table</div>', unsafe_allow_html=True)
    disp = seg_stats.copy()
    disp.columns = ["Segment","Count","Avg Income","Avg GDPP","Avg Life Expec",
                    "Avg Child Mort","Avg Fertility","Avg Inflation"]
    st.dataframe(
        disp.style
            .background_gradient(subset=["Avg Income","Avg GDPP","Avg Life Expec"], cmap="Blues")
            .background_gradient(subset=["Avg Child Mort","Avg Fertility","Avg Inflation"], cmap="Reds")
            .format({"Avg Income":"{:,.0f}","Avg GDPP":"{:,.0f}",
                     "Avg Life Expec":"{:.1f}","Avg Child Mort":"{:.1f}",
                     "Avg Fertility":"{:.2f}","Avg Inflation":"{:.1f}"}),
        use_container_width=True
    )

# -- Main --
def main():
    df_filtered, segment = sidebar_filters()
    page = st.sidebar.radio("Navigate", [
        "Global Overview",
        "Health & Economic Risk",
        "Segmentation Insights",
    ])
    if df_filtered.empty:
        st.warning("No countries match the current filters. Try widening the ranges.")
        return
    if page == "Global Overview":
        page_global_overview(df_filtered)
    elif page == "Health & Economic Risk":
        page_health_economic(df_filtered)
    else:
        page_segmentation(df_filtered)

if __name__ == "__main__":
    main()
