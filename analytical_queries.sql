-- =============================================================================
-- Global Development & Socio-Economic Risk Segmentation Analysis
-- SQL Scripts: DDL + DML + Analytical Queries
-- Database: SQLite (country_stats.db)
-- =============================================================================


-- =============================================================================
-- SECTION 1: DDL - Table Creation
-- =============================================================================

DROP TABLE IF EXISTS country_stats;

CREATE TABLE country_stats (
    country              TEXT    PRIMARY KEY,
    child_mort           REAL    NOT NULL CHECK(child_mort >= 0),
    exports              REAL    NOT NULL,
    health               REAL    NOT NULL CHECK(health >= 0),
    imports              REAL    NOT NULL,
    income               INTEGER NOT NULL CHECK(income >= 0),
    inflation            REAL    NOT NULL,
    life_expec           REAL    NOT NULL CHECK(life_expec BETWEEN 20 AND 100),
    total_fer            REAL    NOT NULL CHECK(total_fer >= 0),
    gdpp                 INTEGER NOT NULL CHECK(gdpp >= 0),
    segment              TEXT    NOT NULL,
    development_index    REAL,
    trade_balance        REAL,
    health_impact_ratio  REAL,
    income_per_life_year REAL,
    risk_flag            INTEGER DEFAULT 0 CHECK(risk_flag IN (0,1))
);

CREATE INDEX IF NOT EXISTS idx_segment    ON country_stats (segment);
CREATE INDEX IF NOT EXISTS idx_income     ON country_stats (income);
CREATE INDEX IF NOT EXISTS idx_child_mort ON country_stats (child_mort);


-- =============================================================================
-- SECTION 2: RULE-BASED SEGMENTATION VIA SQL CASE
-- =============================================================================

-- This query replicates Python segmentation logic using CASE statements.
-- Priority order mirrors the Python assign_segment() function.

SELECT
    country,
    child_mort,
    income,
    life_expec,
    health,
    inflation,
    gdpp,
    CASE
        WHEN child_mort > 80  AND income < 5000                THEN 'High Risk Country'
        WHEN income > 30000   AND life_expec > 78              THEN 'Developed Nation'
        WHEN health < 5       AND child_mort > 70              THEN 'Health Critical'
        WHEN inflation > 15                                    THEN 'High Inflation Risk'
        WHEN gdpp < 2000                                       THEN 'Low GDP Trap'
        WHEN income BETWEEN 8000 AND 30000                     THEN 'Emerging Economy'
        ELSE 'Other'
    END AS segment_sql
FROM country_stats
ORDER BY child_mort DESC;


-- =============================================================================
-- SECTION 3: ANALYTICAL QUERIES
-- =============================================================================

-- - Q1: Average income per segment -
SELECT
    segment,
    COUNT(*)                              AS country_count,
    ROUND(AVG(income), 0)                 AS avg_income,
    ROUND(MIN(income), 0)                 AS min_income,
    ROUND(MAX(income), 0)                 AS max_income,
    ROUND(AVG(life_expec), 1)             AS avg_life_expec,
    ROUND(AVG(child_mort), 1)             AS avg_child_mort
FROM country_stats
GROUP BY segment
ORDER BY avg_income DESC;


-- - Q2: Top 10 high-risk countries (composite risk score) -
SELECT
    country,
    child_mort,
    income,
    life_expec,
    inflation,
    health,
    ROUND(
        (child_mort * 0.5)
        - (income   * 0.0001)
        + (inflation * 0.5),
    2) AS composite_risk_score
FROM country_stats
WHERE segment = 'High Risk Country'
ORDER BY composite_risk_score DESC
LIMIT 10;


-- - Q3: Countries with highest inflation -
SELECT
    country,
    inflation,
    gdpp,
    income,
    segment,
    CASE
        WHEN inflation > 50 THEN 'Extreme'
        WHEN inflation > 20 THEN 'Very High'
        WHEN inflation > 10 THEN 'High'
        ELSE 'Moderate'
    END AS inflation_category
FROM country_stats
ORDER BY inflation DESC
LIMIT 20;


-- - Q4: Countries with lowest GDP per capita -
SELECT
    country,
    gdpp,
    income,
    child_mort,
    life_expec,
    segment
FROM country_stats
ORDER BY gdpp ASC
LIMIT 15;


-- - Q5: Average life expectancy by segment -
SELECT
    segment,
    COUNT(*)                         AS n,
    ROUND(AVG(life_expec), 1)        AS avg_life_expectancy,
    ROUND(MIN(life_expec), 1)        AS min_life_expectancy,
    ROUND(MAX(life_expec), 1)        AS max_life_expectancy,
    ROUND(AVG(child_mort), 1)        AS avg_child_mortality,
    ROUND(AVG(total_fer), 2)         AS avg_fertility_rate
FROM country_stats
GROUP BY segment
ORDER BY avg_life_expectancy DESC;


-- - Q6: Fertility rate comparison across segments -
SELECT
    segment,
    COUNT(*)                           AS n,
    ROUND(AVG(total_fer), 2)           AS avg_fertility,
    ROUND(AVG(gdpp), 0)                AS avg_gdpp,
    ROUND(AVG(income), 0)              AS avg_income
FROM country_stats
GROUP BY segment
ORDER BY avg_fertility DESC;


-- - Q7: Health expenditure vs child mortality (does more spending help?) -
SELECT
    country,
    health,
    child_mort,
    segment,
    ROUND(health / NULLIF(child_mort, 0), 4) AS health_per_death,
    CASE
        WHEN health > 8  AND child_mort < 10 THEN 'Effective Spending'
        WHEN health < 4  AND child_mort > 60 THEN 'Critical Underinvestment'
        WHEN health > 6  AND child_mort > 40 THEN 'Spending Not Translating'
        ELSE 'Moderate'
    END AS spending_effectiveness
FROM country_stats
ORDER BY child_mort DESC;


-- - Q8: High inflation + low GDP (dual risk countries) -
SELECT
    country,
    inflation,
    gdpp,
    income,
    child_mort,
    segment
FROM country_stats
WHERE inflation > 8 AND gdpp < 5000
ORDER BY inflation DESC;


-- - Q9: Income vs life expectancy - income quintile analysis -
SELECT
    CASE
        WHEN income_quintile = 1 THEN 'Q1 - Lowest'
        WHEN income_quintile = 2 THEN 'Q2'
        WHEN income_quintile = 3 THEN 'Q3'
        WHEN income_quintile = 4 THEN 'Q4'
        WHEN income_quintile = 5 THEN 'Q5 - Highest'
    END AS income_quintile_label,
    COUNT(*)                        AS n,
    ROUND(AVG(income), 0)           AS avg_income,
    ROUND(AVG(life_expec), 1)       AS avg_life_expec,
    ROUND(AVG(child_mort), 1)       AS avg_child_mort,
    ROUND(AVG(total_fer), 2)        AS avg_fertility
FROM (
    SELECT *,
        NTILE(5) OVER (ORDER BY income ASC) AS income_quintile
    FROM country_stats
)
GROUP BY income_quintile
ORDER BY income_quintile;


-- - Q10: Development Index ranking -
SELECT
    country,
    segment,
    ROUND(development_index, 2)   AS development_index,
    income,
    gdpp,
    life_expec,
    child_mort,
    RANK() OVER (ORDER BY development_index DESC) AS dev_rank
FROM country_stats
ORDER BY development_index DESC
LIMIT 20;


-- - Q11: Aid prioritization score (composite) -
-- Higher score = higher aid priority
SELECT
    country,
    segment,
    child_mort,
    income,
    life_expec,
    health,
    ROUND(
        (child_mort      * 1.5)
      + (100 - life_expec) * 1.0
      + CASE WHEN income < 2000 THEN 50 ELSE 0 END
      + CASE WHEN health < 4   THEN 30 ELSE 0 END
      + (inflation       * 0.3),
    2) AS aid_priority_score
FROM country_stats
ORDER BY aid_priority_score DESC
LIMIT 20;


-- - Q12: Trade balance analysis by segment -
SELECT
    segment,
    COUNT(*)                               AS n,
    ROUND(AVG(trade_balance), 2)           AS avg_trade_balance,
    SUM(CASE WHEN trade_balance > 0 THEN 1 ELSE 0 END) AS surplus_countries,
    SUM(CASE WHEN trade_balance < 0 THEN 1 ELSE 0 END) AS deficit_countries
FROM country_stats
GROUP BY segment
ORDER BY avg_trade_balance DESC;


-- - Dashboard Filter Queries (simulating Streamlit SQL-first approach) -

-- Filter by Segment
-- SELECT * FROM country_stats WHERE segment = :segment_filter;

-- Filter by Income Range
-- SELECT * FROM country_stats WHERE income BETWEEN :income_min AND :income_max;

-- Filter by Inflation Range
-- SELECT * FROM country_stats WHERE inflation BETWEEN :inf_min AND :inf_max;

-- Filter by Fertility Rate
-- SELECT * FROM country_stats WHERE total_fer <= :max_fertility;

-- Combined filter (parameterised)
-- SELECT * FROM country_stats
-- WHERE (:segment  IS NULL OR segment = :segment)
--   AND income    BETWEEN :inc_lo AND :inc_hi
--   AND inflation BETWEEN :inf_lo AND :inf_hi
--   AND total_fer <= :max_fer
-- ORDER BY child_mort DESC;
