# - Global Development & Socio-Economic Risk Segmentation Analysis

**GUVI - HCL Capstone Project** | Domain: Economic Analytics / Public Policy

---

## Overview
This project analyzes country-level socio-economic data to help an international development organization allocate aid effectively. It covers:
- Data cleaning & feature engineering (Python / Pandas)
- Rule-based country segmentation (6 categories)
- Exploratory data analysis with 6 publication-quality charts
- SQL data model with 12 analytical queries
- 3-page interactive Streamlit dashboard (SQL-filtered)

---

## Quick Start

### Prerequisites
```bash
pip install pandas numpy matplotlib seaborn plotly streamlit sqlalchemy
```

### Run Pipeline
```bash
# Step 1: Generate dataset (154 countries)
python3 data/generate_data.py

# Step 2: Full analysis (cleaning - EDA - SQL export)
python3 notebooks/analysis.py

# Step 3: Launch interactive dashboard
streamlit run dashboard/app.py
```

Dashboard opens at **http://localhost:8501**

---

## Project Structure
```
- data/
-   - generate_data.py       # Country data generator
-   - country_data.csv       # Raw dataset
-   - country_data_clean.csv # Cleaned + enriched
-   - country_stats.db       # SQLite database
- notebooks/
-   - analysis.py            # EDA + cleaning + segmentation
- sql/
-   - analytical_queries.sql # DDL + 12 analytical queries
- dashboard/
-   - app.py                 # Streamlit dashboard (3 pages)
- outputs/figures/           # Generated EDA charts
- reports/
    - project_report.md      # Full findings report
```

---

## Segmentation Rules
| Segment | Rule |
|---------|------|
| High Risk Country | child_mort > 80 AND income < 5,000 |
| Developed Nation | income > 30,000 AND life_expec > 78 |
| Health Critical | health < 5 AND child_mort > 70 |
| High Inflation Risk | inflation > 15 |
| Low GDP Trap | gdpp < 2,000 |
| Emerging Economy | income BETWEEN 8,000 AND 30,000 |

---

## Key Findings
- **13 High-Risk countries** (all Sub-Saharan Africa) average 104 child deaths per 1,000
- **Child mortality** is the single strongest predictor of life expectancy (r = -0.91)
- **Fertility rate** shows the strongest inverse relationship with GDP (r = -0.83)
- **Chad, Somalia, Niger** are top aid-priority countries by composite score
- Health spending alone doesn't reduce mortality - system quality matters

## Tech Stack
`Python` - `Pandas` - `NumPy` - `Matplotlib` - `Seaborn` - `Plotly` - `Streamlit` - `SQLite`
