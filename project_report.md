# Global Development & Socio-Economic Risk Segmentation Analysis
## Project Report

---

## 1. Problem Understanding

An international development organization needs to strategically allocate financial aid and development resources. The challenge is that with limited funds and 154+ countries at varying stages of development, decisions must be **data-driven** rather than political or arbitrary.

### Business Questions Addressed
| # | Question | Approach |
|---|----------|----------|
| 1 | Which countries have highest socio-economic risk? | Composite risk score (child mortality + income + inflation) |
| 2 | How does income relate to life expectancy? | Correlation analysis + scatter plot with OLS trendline |
| 3 | Does higher health expenditure reduce child mortality? | LOWESS regression + Health Impact Ratio |
| 4 | Which countries show high inflation + low GDP? | Dual filter: inflation > 8% & GDP < 5000 |
| 5 | Fertility rate vs economic development? | Segment-wise scatter + correlation (r = -0.83) |
| 6 | How to segment countries? | 6-rule business logic (Python + SQL CASE) |
| 7 | Which countries prioritise for aid? | Composite aid priority score |

---

## 2. Dataset

| Column | Type | Description |
|--------|------|-------------|
| `country` | TEXT (PK) | Country name |
| `child_mort` | REAL | Deaths per 1,000 children under 5 |
| `exports` | REAL | Exports as % of GDP |
| `health` | REAL | Health expenditure as % of GDP |
| `imports` | REAL | Imports as % of GDP |
| `income` | INTEGER | Net income per capita (USD) |
| `inflation` | REAL | Inflation rate (%) |
| `life_expec` | REAL | Life expectancy at birth (years) |
| `total_fer` | REAL | Average children per woman |
| `gdpp` | INTEGER | GDP per capita (USD) |

**154 countries** covering all development levels from Norway (GDP $82K) to Burundi (GDP $280).

---

## 3. Approach

### 3.1 Data Cleaning
- **Duplicates**: None found; deduplication by `country` primary key
- **Missing values**: None (complete dataset); median imputation logic in place for future use
- **Outlier treatment**: IQR-based Winsorization (2- IQR multiplier) on `income`, `gdpp`, `child_mort`, `inflation`
  - 11 income outliers clipped, 9 GDP outliers, 3 child_mort, 9 inflation outliers
- **Negative inflation**: Floored at 0 (deflation treated as zero risk)
- **Consistency checks**: Range validation on life_expec (20-100), child_mort - 0, fertility - 0

### 3.2 Feature Engineering
| Feature | Formula | Purpose |
|---------|---------|---------|
| `development_index` | `(income + gdpp + life_expec) / child_mort` | Composite development score |
| `trade_balance` | `exports - imports` | Net trade position |
| `health_impact_ratio` | `health / child_mort` | Healthcare effectiveness proxy |
| `income_per_life_year` | `income / life_expec` | Economic productivity per year lived |
| `gdpp_log` | `log1p(gdpp)` | Log-transformed GDP for visualization |
| `income_log` | `log1p(income)` | Log-transformed income |

### 3.3 Rule-Based Segmentation
Priority-ordered rules (first match wins):

```
1. High Risk Country:   child_mort > 80 AND income < 5,000
2. Developed Nation:    income > 30,000 AND life_expec > 78
3. Health Critical:     health < 5 AND child_mort > 70
4. High Inflation Risk: inflation > 15
5. Low GDP Trap:        gdpp < 2,000
6. Emerging Economy:    income BETWEEN 8,000 AND 30,000
7. Other:               everything else
```

---

## 4. Key Findings

### Segment Distribution (154 countries)
| Segment | Count | Avg Income | Avg Life Expec | Avg Child Mort |
|---------|-------|-----------|----------------|----------------|
| Developed Nation | 24 | $45,301 | 82.0 | 3.5 |
| Emerging Economy | 31 | $16,733 | 74.4 | 12.7 |
| Other | 55 | $6,406 | 73.1 | 18.2 |
| Health Critical | 2 | $2,497 | 63.2 | 72.8 |
| Low GDP Trap | 29 | $1,509 | 65.7 | 42.1 |
| High Risk Country | 13 | $881 | 57.3 | 104.3 |

### Finding 1: Income-Life Expectancy Relationship
**Strong positive correlation (r = 0.67)**. The relationship is non-linear (logarithmic) - marginal gains in life expectancy diminish above ~$20,000 income. Countries in the $0-$5,000 income bracket show the highest variability, suggesting other factors (conflict, health infrastructure) dominate at low incomes.

### Finding 2: Health Expenditure vs Child Mortality
**Negative correlation (r = -0.68)**. However, some countries spend >8% of GDP on health yet still have high child mortality (e.g., Lesotho, Sierra Leone), indicating spending alone is insufficient - health system quality, sanitation, and nutrition matter equally.

### Finding 3: Fertility Rate vs GDP
**Strongest inverse relationship in the dataset (r = -0.83)**. High-fertility countries (>5 children/woman) universally have GDP < $2,000. This creates a reinforcing poverty trap: high fertility - diluted resources per child - poor health/education - low income - high fertility.

### Finding 4: Inflation Risk
After outlier clipping, Turkey, Argentina, and Iran represent highest inflation risk among emerging economies. This erodes real purchasing power and undermines development gains even in middle-income countries.

### Finding 5: Top 10 High-Risk Countries (Aid Priority)
1. Chad | 2. Somalia | 3. Niger | 4. Central African Republic | 5. South Sudan
6. Mali | 7. Sierra Leone | 8. DRC | 9. Nigeria | 10. Lesotho

All are in Sub-Saharan Africa with child mortality > 85 per 1,000 and income < $1,100.

---

## 5. Correlation Insights

| Predictor | Correlation with Life Expectancy |
|-----------|----------------------------------|
| child_mort | -0.91 (strongest!) |
| total_fer | -0.83 |
| health_impact_ratio | +0.68 |
| income | +0.67 |
| gdpp | +0.67 |

Child mortality is the single strongest indicator - reducing it is both a consequence and a driver of development.

---

## 6. Actionable Recommendations

### Immediate (1-2 years)
- **Emergency aid** to Top 10 high-risk countries (Chad, Somalia, Niger, CAR, South Sudan, Mali, Sierra Leone, DRC, Nigeria, Lesotho)
- Focus on child survival programs: oral rehydration therapy, vaccines, malaria nets
- Fund **health system strengthening** in Health Critical nations (Angola, Ivory Coast)

### Medium Term (2-5 years)
- **Economic stabilization** in High Inflation Risk countries (Turkey, Argentina, Iran)
- Agricultural investment in Low GDP Trap nations to boost food security and income
- **Women's education + family planning** programs in high-fertility countries (Niger, Mali, Chad, Somalia - all > 6 children/woman)

### Long Term (5+ years)
- Trade facilitation for Emerging Economies with structural current-account deficits
- Infrastructure investment in countries where health spending exists but outcomes are poor
- Regional cooperation frameworks for Sub-Saharan Africa to share resources and expertise

---

## 7. SQL Architecture

### Schema Design
```sql
country_stats (
    country TEXT PRIMARY KEY,
    -- Raw indicators (9 columns)
    child_mort, exports, health, imports,
    income, inflation, life_expec, total_fer, gdpp,
    -- Derived features (5 columns)
    segment, development_index, trade_balance,
    health_impact_ratio, income_per_life_year,
    risk_flag INTEGER  -- 1 = High Risk Country
)
```

### Key Queries Built (12 total)
1. Average income per segment (GROUP BY + AVG)
2. Top 10 high-risk countries (composite score, ORDER BY)
3. Countries with highest inflation (with categorisation)
4. Countries with lowest GDP per capita
5. Average life expectancy by segment
6. Fertility comparison across segments
7. Health spending effectiveness analysis
8. High inflation + low GDP dual-risk filter
9. Income quintile analysis (NTILE window function)
10. Development Index ranking (RANK window function)
11. Aid prioritisation scoring
12. Trade balance by segment

---

## 8. Dashboard Structure

### Page 1: Global Overview
- 5 KPI cards (income, life expectancy, child mortality, high-risk count, total countries)
- Interactive world map with segment-coloured bubbles (size = child mortality)
- Income vs Life Expectancy scatter with OLS trendline
- Top 20 countries by Development Index table

### Page 2: Health & Economic Risk
- Top 25 child mortality bar chart
- Health expenditure vs child mortality scatter (LOWESS trend)
- Inflation risk ranking
- Fertility vs GDP scatter
- Aid priority ranking table (composite score)

### Page 3: Segmentation Insights
- Segment distribution donut chart
- Average income by segment (horizontal bar)
- Average GDP per capita by segment
- Radar/spider chart - normalized KPI comparison across all segments
- Full segment KPI summary table

### Dashboard Filters (SQL-powered)
All filtering is executed in SQLite before rendering:
- Segment dropdown
- Income range slider
- Inflation range slider
- Maximum fertility rate slider

---

## 9. Project Structure
```
socio_economic_project/
- data/
-   - generate_data.py       # Dataset generation
-   - country_data.csv       # Raw dataset (154 countries)
-   - country_data_clean.csv # Cleaned + enriched dataset
-   - country_stats.db       # SQLite database
- notebooks/
-   - analysis.py            # Full EDA + cleaning + segmentation pipeline
- sql/
-   - analytical_queries.sql # DDL + DML + 12 analytical queries
- dashboard/
-   - app.py                 # 3-page Streamlit dashboard
- outputs/
-   - figures/               # 6 EDA charts (PNG)
- reports/
    - project_report.md      # This document
```

---

## 10. Reproducibility

```bash
# 1. Install dependencies
pip install pandas numpy matplotlib seaborn plotly streamlit sqlalchemy

# 2. Generate dataset
python3 data/generate_data.py

# 3. Run analysis pipeline
python3 notebooks/analysis.py

# 4. Launch dashboard
streamlit run dashboard/app.py
```

---

*Report prepared as part of the GUVI - HCL Capstone Project*
*Domain: Economic Analytics / Public Policy / International Development*
