"""
Global Development & Socio-Economic Risk Segmentation Analysis
Full pipeline: clean -> feature engineering -> segmentation -> EDA -> SQL export

Run: python analysis_pipeline.py
     (run generate_data.py first to create country_data.csv)
"""

import os
import warnings
import sqlite3

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns

warnings.filterwarnings("ignore")

# -- All paths relative to this script's folder --
SCRIPT_DIR  = os.path.dirname(os.path.abspath(__file__))
DATA_RAW    = os.path.join(SCRIPT_DIR, "country_data.csv")
DATA_CLEAN  = os.path.join(SCRIPT_DIR, "country_data_clean.csv")
DB_PATH     = os.path.join(SCRIPT_DIR, "country_stats.db")
FIG_DIR     = os.path.join(SCRIPT_DIR, "figures")
os.makedirs(FIG_DIR, exist_ok=True)

# -- Plot style --
plt.rcParams.update({
    "figure.dpi":       130,
    "figure.facecolor": "#0f172a",
    "axes.facecolor":   "#1e293b",
    "axes.edgecolor":   "#334155",
    "axes.labelcolor":  "#e2e8f0",
    "axes.titlecolor":  "#f8fafc",
    "xtick.color":      "#94a3b8",
    "ytick.color":      "#94a3b8",
    "text.color":       "#e2e8f0",
    "grid.color":       "#334155",
    "grid.alpha":       0.5,
    "legend.facecolor": "#1e293b",
    "legend.edgecolor": "#334155",
})

SEGMENT_COLORS = {
    "Developed Nation":   "#22d3ee",
    "Emerging Economy":   "#a78bfa",
    "High Risk Country":  "#f87171",
    "High Inflation Risk":"#fbbf24",
    "Health Critical":    "#fb923c",
    "Low GDP Trap":       "#f472b6",
    "Other":              "#94a3b8",
}

# =============================================================================
# 1. LOAD & VALIDATE
# =============================================================================
def load_and_validate(path):
    print("\n" + "="*60)
    print("  STEP 1: DATA LOADING & VALIDATION")
    print("="*60)
    if not os.path.exists(path):
        raise FileNotFoundError(
            "country_data.csv not found.\n"
            "Please run  python generate_data.py  first."
        )
    df = pd.read_csv(path)
    print("  Rows: {}  |  Columns: {}".format(len(df), len(df.columns)))
    numeric_cols = ["child_mort","exports","health","imports",
                    "income","inflation","life_expec","total_fer","gdpp"]
    for col in numeric_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    print("  Missing values:\n" + df.isnull().sum().to_string())
    print("  Duplicates: {}".format(df.duplicated().sum()))
    return df

# =============================================================================
# 2. CLEAN
# =============================================================================
def _iqr_bounds(series, multiplier=2.0):
    q1, q3 = series.quantile(0.25), series.quantile(0.75)
    iqr = q3 - q1
    return q1 - multiplier * iqr, q3 + multiplier * iqr

def clean_data(df):
    print("\n" + "="*60)
    print("  STEP 2: DATA CLEANING")
    print("="*60)
    df = df.copy()
    before = len(df)
    df.drop_duplicates(subset="country", inplace=True)
    print("  Duplicates removed: {}".format(before - len(df)))

    numeric_cols = df.select_dtypes(include=np.number).columns
    filled = 0
    for col in numeric_cols:
        n = df[col].isna().sum()
        if n:
            df[col].fillna(df[col].median(), inplace=True)
            filled += n
    print("  Missing values imputed: {}".format(filled))

    for col in ["income", "gdpp", "child_mort", "inflation"]:
        lo, hi = _iqr_bounds(df[col])
        n_clipped = ((df[col] < lo) | (df[col] > hi)).sum()
        df[col] = df[col].clip(lower=max(0, lo), upper=hi)
        print("  Outliers clipped in '{}': {}  [bounds: {:.1f} - {:.1f}]".format(
              col, n_clipped, max(0, lo), hi))

    neg_inf = (df["inflation"] < 0).sum()
    if neg_inf:
        df["inflation"] = df["inflation"].clip(lower=0)
        print("  Negative inflation fixed: {} rows".format(neg_inf))

    assert (df["child_mort"] >= 0).all()
    assert (df["life_expec"].between(20, 100)).all()
    print("  Consistency checks passed")
    print("  Clean shape: {}".format(df.shape))
    return df

# =============================================================================
# 3. FEATURE ENGINEERING
# =============================================================================
def engineer_features(df):
    print("\n" + "="*60)
    print("  STEP 3: FEATURE ENGINEERING")
    print("="*60)
    df = df.copy()
    safe_cm = df["child_mort"].replace(0, 0.1)
    df["development_index"]   = (df["income"] + df["gdpp"] + df["life_expec"]) / safe_cm
    df["trade_balance"]       = df["exports"] - df["imports"]
    df["health_impact_ratio"] = df["health"] / safe_cm
    df["income_per_life_year"]= df["income"] / df["life_expec"]
    df["gdpp_log"]            = np.log1p(df["gdpp"])
    df["income_log"]          = np.log1p(df["income"])
    for feat in ["development_index", "trade_balance", "health_impact_ratio"]:
        print("  {}: min={:.2f}  max={:.2f}  mean={:.2f}".format(
              feat, df[feat].min(), df[feat].max(), df[feat].mean()))
    return df

# =============================================================================
# 4. SEGMENTATION
# =============================================================================
def assign_segment(row):
    if row["child_mort"] > 80 and row["income"] < 5000:
        return "High Risk Country"
    if row["income"] > 30000 and row["life_expec"] > 78:
        return "Developed Nation"
    if row["health"] < 5 and row["child_mort"] > 70:
        return "Health Critical"
    if row["inflation"] > 15:
        return "High Inflation Risk"
    if row["gdpp"] < 2000:
        return "Low GDP Trap"
    if 8000 <= row["income"] <= 30000:
        return "Emerging Economy"
    return "Other"

def segment_data(df):
    print("\n" + "="*60)
    print("  STEP 4: SEGMENTATION")
    print("="*60)
    df = df.copy()
    df["segment"] = df.apply(assign_segment, axis=1)
    print(df["segment"].value_counts().to_string())
    return df

# =============================================================================
# 5. EDA
# =============================================================================
def _savefig(fig, name):
    path = os.path.join(FIG_DIR, name + ".png")
    fig.savefig(path, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)
    print("  Saved: figures/" + name + ".png")

def eda_univariate(df):
    print("\n-- Univariate Analysis --")
    cols    = ["income","child_mort","life_expec","gdpp","total_fer","inflation","health"]
    palette = ["#22d3ee","#a78bfa","#f87171","#fbbf24","#34d399","#fb923c","#f472b6"]
    fig, axes = plt.subplots(2, 4, figsize=(18, 9))
    fig.suptitle("Univariate Distributions", fontsize=15, fontweight="bold",
                 color="#f8fafc", y=1.01)
    axes = axes.flatten()
    for i, col in enumerate(cols):
        ax   = axes[i]
        data = df[col].dropna()
        ax.hist(data, bins=28, color=palette[i], edgecolor="none", alpha=0.85)
        ax.axvline(data.median(), color="#f8fafc", ls="--", lw=1.2,
                   label="Median: {:.1f}".format(data.median()))
        ax.set_title(col.replace("_"," ").title(), fontsize=11, fontweight="bold")
        ax.legend(fontsize=8)
        ax.grid(axis="y", alpha=0.4)
    axes[-1].set_visible(False)
    fig.tight_layout()
    _savefig(fig, "01_univariate_distributions")

def eda_bivariate(df):
    print("\n-- Bivariate Analysis --")
    seg_col = df["segment"].map(SEGMENT_COLORS).fillna("#94a3b8")
    pairs = [
        ("income_log",    "life_expec",  "Log(Income) vs Life Expectancy"),
        ("health",        "child_mort",  "Health Expenditure vs Child Mortality"),
        ("gdpp_log",      "total_fer",   "Log(GDP) vs Fertility Rate"),
        ("inflation",     "gdpp_log",    "Inflation vs Log(GDP)"),
        ("trade_balance", "income_log",  "Trade Balance vs Log(Income)"),
    ]
    fig, axes = plt.subplots(2, 3, figsize=(18, 11))
    fig.suptitle("Bivariate Analysis", fontsize=14, fontweight="bold", y=1.01)
    axes = axes.flatten()
    for i, (xcol, ycol, title) in enumerate(pairs):
        ax = axes[i]
        ax.scatter(df[xcol], df[ycol], c=seg_col, alpha=0.75, s=55,
                   linewidths=0.3, edgecolors="#0f172a")
        valid = df[[xcol, ycol]].dropna()
        m, b  = np.polyfit(valid[xcol], valid[ycol], 1)
        xr    = np.linspace(valid[xcol].min(), valid[xcol].max(), 100)
        ax.plot(xr, m*xr+b, color="#fbbf24", lw=1.5, ls="--", alpha=0.9)
        ax.set_title(title, fontsize=11, fontweight="bold")
        ax.set_xlabel(xcol.replace("_"," ").title(), fontsize=9)
        ax.set_ylabel(ycol.replace("_"," ").title(), fontsize=9)
        ax.grid(alpha=0.3)
    handles = [plt.Line2D([0],[0], marker="o", color="w",
               markerfacecolor=c, markersize=8, label=s)
               for s, c in SEGMENT_COLORS.items()]
    axes[-1].legend(handles=handles, loc="center", fontsize=9,
                    title="Segments", framealpha=0.9)
    axes[-1].axis("off")
    fig.tight_layout()
    _savefig(fig, "02_bivariate_analysis")

def eda_correlation(df):
    print("\n-- Correlation Heatmap --")
    num_cols = ["child_mort","exports","health","imports","income","inflation",
                "life_expec","total_fer","gdpp","development_index",
                "trade_balance","health_impact_ratio"]
    corr = df[num_cols].corr()
    mask = np.triu(np.ones_like(corr, dtype=bool), k=1)
    fig, ax = plt.subplots(figsize=(14, 11))
    sns.heatmap(corr, mask=mask, cmap=sns.diverging_palette(230, 20, as_cmap=True),
                center=0, annot=True, fmt=".2f", annot_kws={"size": 7.5},
                linewidths=0.5, linecolor="#0f172a", square=True, ax=ax,
                cbar_kws={"shrink": 0.8})
    ax.set_title("Correlation Heatmap", fontsize=14, fontweight="bold", pad=14)
    fig.tight_layout()
    _savefig(fig, "03_correlation_heatmap")
    top = corr["life_expec"].drop("life_expec").abs().sort_values(ascending=False)
    print("\n  Top predictors of Life Expectancy:")
    print(top.head(5).to_string())

def eda_segmentation(df):
    print("\n-- Segment KPI Analysis --")
    seg_order = list(SEGMENT_COLORS.keys())
    kpis = [("income","Avg Income (USD)"),("child_mort","Avg Child Mortality"),
            ("life_expec","Avg Life Expectancy")]
    fig, axes = plt.subplots(1, 3, figsize=(18, 7))
    fig.suptitle("Segment-Wise KPI Comparison", fontsize=14, fontweight="bold")
    for ax, (col, label) in zip(axes, kpis):
        grouped = df.groupby("segment")[col].mean().reindex(seg_order).dropna()
        colors  = [SEGMENT_COLORS[s] for s in grouped.index]
        bars    = ax.barh(grouped.index, grouped.values, color=colors, height=0.6)
        for bar, val in zip(bars, grouped.values):
            ax.text(bar.get_width()*1.01, bar.get_y()+bar.get_height()/2,
                    "{:,.0f}".format(val), va="center", fontsize=8.5, color="#f8fafc")
        ax.set_xlabel(label, fontsize=10)
        ax.set_title(label, fontsize=11, fontweight="bold")
        ax.grid(axis="x", alpha=0.3)
        ax.invert_yaxis()
    fig.tight_layout()
    _savefig(fig, "04_segment_kpis")

def eda_top_risk(df):
    print("\n-- Top Risk Countries --")
    risk_df = (df[df["segment"] == "High Risk Country"]
               .assign(risk_score=lambda d: d["child_mort"]*0.5
                                          - d["income"]*0.0001
                                          + d["inflation"]*0.5)
               .sort_values("risk_score", ascending=False)
               .head(15))
    fig, ax = plt.subplots(figsize=(14, 7))
    colors  = plt.cm.Reds(np.linspace(0.4, 0.9, len(risk_df)))[::-1]
    ax.barh(risk_df["country"], risk_df["risk_score"], color=colors)
    ax.set_xlabel("Composite Risk Score", fontsize=11)
    ax.set_title("Top 15 High-Risk Countries", fontsize=13, fontweight="bold")
    ax.invert_yaxis()
    ax.grid(axis="x", alpha=0.3)
    fig.tight_layout()
    _savefig(fig, "05_top_risk_countries")

def eda_fertility_gdp(df):
    fig, ax = plt.subplots(figsize=(13, 8))
    for seg, color in SEGMENT_COLORS.items():
        sub = df[df["segment"] == seg]
        ax.scatter(sub["gdpp"], sub["total_fer"], c=color, label=seg,
                   alpha=0.8, s=65, edgecolors="#0f172a", linewidths=0.4)
    ax.set_xlabel("GDP per Capita (USD)", fontsize=11)
    ax.set_ylabel("Fertility Rate", fontsize=11)
    ax.set_title("Fertility Rate vs GDP per Capita", fontsize=13, fontweight="bold")
    ax.legend(fontsize=9)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    _savefig(fig, "06_fertility_vs_gdp")

def run_eda(df):
    print("\n" + "="*60)
    print("  STEP 5: EDA")
    print("="*60)
    eda_univariate(df)
    eda_bivariate(df)
    eda_correlation(df)
    eda_segmentation(df)
    eda_top_risk(df)
    eda_fertility_gdp(df)

# =============================================================================
# 6. SQL EXPORT
# =============================================================================
def export_to_sql(df, db_path):
    print("\n" + "="*60)
    print("  STEP 6: SQL EXPORT")
    print("="*60)
    conn = sqlite3.connect(db_path)
    cur  = conn.cursor()
    cur.executescript("""
        DROP TABLE IF EXISTS country_stats;
        CREATE TABLE country_stats (
            country              TEXT PRIMARY KEY,
            child_mort           REAL,
            exports              REAL,
            health               REAL,
            imports              REAL,
            income               INTEGER,
            inflation            REAL,
            life_expec           REAL,
            total_fer            REAL,
            gdpp                 INTEGER,
            segment              TEXT,
            development_index    REAL,
            trade_balance        REAL,
            health_impact_ratio  REAL,
            income_per_life_year REAL,
            risk_flag            INTEGER
        );
        CREATE INDEX IF NOT EXISTS idx_segment    ON country_stats(segment);
        CREATE INDEX IF NOT EXISTS idx_income     ON country_stats(income);
        CREATE INDEX IF NOT EXISTS idx_child_mort ON country_stats(child_mort);
    """)
    export_cols = ["country","child_mort","exports","health","imports","income",
                   "inflation","life_expec","total_fer","gdpp","segment",
                   "development_index","trade_balance","health_impact_ratio",
                   "income_per_life_year"]
    df_out = df[export_cols].copy()
    df_out["risk_flag"] = (df_out["segment"] == "High Risk Country").astype(int)
    df_out.to_sql("country_stats", conn, if_exists="replace", index=False)
    conn.commit()
    count = cur.execute("SELECT COUNT(*) FROM country_stats").fetchone()[0]
    print("  Rows inserted: {}".format(count))
    print("  Database: " + db_path)
    conn.close()

# =============================================================================
# 7. KPI SUMMARY
# =============================================================================
def kpi_summary(df):
    print("\n" + "="*60)
    print("  STEP 7: KPI SUMMARY")
    print("="*60)
    kpis = {
        "total_countries":     len(df),
        "avg_income":          round(df["income"].mean(), 0),
        "avg_life_expectancy": round(df["life_expec"].mean(), 1),
        "avg_child_mortality": round(df["child_mort"].mean(), 1),
        "high_risk_countries": int((df["segment"] == "High Risk Country").sum()),
        "developed_nations":   int((df["segment"] == "Developed Nation").sum()),
        "emerging_economies":  int((df["segment"] == "Emerging Economy").sum()),
        "low_gdp_trap":        int((df["segment"] == "Low GDP Trap").sum()),
        "avg_gdpp":            round(df["gdpp"].mean(), 0),
    }
    for k, v in kpis.items():
        print("  {:<35} {}".format(k, v))
    return kpis

# =============================================================================
# MAIN
# =============================================================================
def run_pipeline():
    print("\n" + "#"*60)
    print("  GLOBAL DEVELOPMENT & SOCIO-ECONOMIC RISK ANALYSIS")
    print("#"*60)
    df_raw   = load_and_validate(DATA_RAW)
    df_clean = clean_data(df_raw)
    df_feat  = engineer_features(df_clean)
    df_seg   = segment_data(df_feat)
    run_eda(df_seg)
    export_to_sql(df_seg, DB_PATH)
    kpi_summary(df_seg)
    df_seg.to_csv(DATA_CLEAN, index=False)
    print("\n  Clean dataset saved -> " + DATA_CLEAN)
    print("\n" + "#"*60)
    print("  PIPELINE COMPLETE")
    print("#"*60)
    return df_seg

if __name__ == "__main__":
    run_pipeline()
