**English** | [简体中文](README.md)

# Olist Brazilian E-Commerce Multi-Table Transaction Analytics

An end-to-end data analytics project: from 9 raw CSV tables to a MySQL star schema, 12 business questions, RFM customer segmentation and delivery–review analysis, finished with Power BI and an interactive Streamlit dashboard.

The data is the public Olist Brazilian E-Commerce dataset on Kaggle (anonymized orders from 2016-09 to 2018-10, about 99k orders and 113k order items).

[![Streamlit App](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://whitebai-1-olist-ecommerce-analysis-dashboardapp-cncpmw.streamlit.app/)

**🔗 Live interactive dashboard**: <https://whitebai-1-olist-ecommerce-analysis-dashboardapp-cncpmw.streamlit.app/>
(The free instance may sleep when idle; the first visit can take 30–60 seconds to wake up and download the data bundle.)

---

## Highlights

- **Complete pipeline**: data profiling → cleaning → MySQL modeling (10 tables, 7 foreign keys, views) → 12 business SQL questions → RFM and delivery/rating deep dives → Power BI and Streamlit visualization.
- **Rigorous metric definitions**: payment GMV is separated from item-level GMV; repeat purchase uses `customer_unique_id`; when an order has multiple reviews, the latest one is used; timestamps are kept to the second; truncated first/last months are explicitly flagged.
- **Reproducible**: scripts are provided for cleaning, loading, running SQL, charting and exporting BI data. The database password is entered interactively or read from an environment variable and is never committed.
- **Two dashboards**:
  - `olist数据看板.pbix`: Power BI star model with DAX measures.
  - `dashboard/`: an interactive Chinese Streamlit + Plotly dashboard that runs without MySQL.

### Key results (delivered-order scope)

| Metric | Value |
| --- | --- |
| GMV (payment basis) | R$ 15,422,461.77 |
| Average order value | R$ 159.85 |
| Repeat-purchase rate (by unique customer, ≥2 orders) | ~3.00% |
| Average delivery time | ~12.6 days |
| Delivery vs. rating | Late orders have a sharply higher bad-review rate; orders delivered after 30 days exceed a 60% bad-review rate |
| RFM | “At-risk high-value” and “high-potential development” segments together contribute over ~60% of GMV |

---

## Repository structure

```
olist/
├── *.csv                         # [not committed] 9 raw Kaggle tables, download separately
├── Olist Data Analysis.ipynb     # Upstream reference notebook (EDA / 12 questions prototype)
├── olist数据看板.pbix             # Power BI report with model and visuals
├── Sales Analysis Dashboard.pdf  # Exported dashboard PDF
├── Olist分析脚本与结果.zip         # Packaged scripts, SQL, charts and results
├── dashboard/                    # Streamlit app + launcher + README
└── analysis/
    ├── 01_profile.py             # Data-quality profiling
    ├── 02_clean.py               # Cleaning/standardization -> clean/
    ├── 03_load_mysql.py          # Parent-first MySQL loader (interactive password)
    ├── 06_run_sql.py             # Batch SQL runner with CSV export
    ├── 08_charts.py              # RFM and delivery charts
    ├── 09_powerbi_export.py      # Star-schema CSV export for Power BI
    ├── 10_build_word.py          # Generates the Word walkthrough
    ├── sql/
    │   ├── 01_schema.sql         # DDL (InnoDB / utf8mb4 / indexes)
    │   ├── 02_foreign_keys.sql   # Foreign keys and join keys
    │   ├── 03_views.sql          # Order/item/review aggregation views
    │   ├── 04_business_12.sql    # 12 business questions
    │   └── 05_rfm_delivery.sql   # RFM segmentation and delivery analysis
    ├── powerbi/
    │   ├── PowerBI建模指南.md     # Modeling, 4 required charts and dashboard layout
    │   ├── PowerBI-MCP配置说明.md # Microsoft Power BI MCP setup
    │   ├── 度量值.dax             # GMV/AOV/repeat rate/bad-review DAX
    │   └── data/                 # [not committed] generated star-schema CSVs
    ├── output/                   # Profiling reports, SQL results, summaries
    │   └── query_results/        # 28 small result CSVs kept as run evidence
    ├── figures/                  # RFM and delivery PNG charts
    ├── 数据字典.md / ER关系图.md
    └── clean/                    # [not committed] cleaned CSVs
```

---

## Quick start

### 1. Download the data

Download the 9 CSVs from Kaggle and place them in the repository root (next to this README):

<https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce>

### 2. Python environment

Python 3.10+ is recommended:

```powershell
pip install pandas numpy matplotlib sqlalchemy pymysql python-dotenv streamlit plotly openpyxl
pip install python-docx   # only for generating the Word manual
```

### 3. Profile and clean

```powershell
python analysis/01_profile.py
python analysis/02_clean.py
```

### 4. (Optional) Load MySQL and run the SQL analysis

The project uses a standalone MySQL 8.0 instance on port `3307` (coexisting with an older 5.5 instance on `3306`):

```powershell
mysql -h 127.0.0.1 -P 3307 -u root -p olist < analysis/sql/01_schema.sql
mysql -h 127.0.0.1 -P 3307 -u root -p olist < analysis/sql/02_foreign_keys.sql

python analysis/03_load_mysql.py   # or set OLIST_MYSQL_PWD
python analysis/06_run_sql.py
```

MySQL is optional; the cleaned CSVs can also be queried with DuckDB/pandas.

### 5. Run the Streamlit dashboard

The dashboard reads the star-schema CSVs under `analysis/powerbi/data/`. Generate them if the folder is empty:

```powershell
python analysis/09_powerbi_export.py
```

Then:

```powershell
cd dashboard
python -m streamlit run app.py
```

Or double-click `dashboard/启动看板.bat` on Windows and open <http://localhost:8501>.

### 6. Power BI dashboard

Follow `analysis/powerbi/PowerBI建模指南.md`: import the CSVs from `analysis/powerbi/data/`, build the dimension relationships, paste the measures from `度量值.dax`, and create the monthly trend, category Top 10, state map and rating-distribution charts.

---

## Key findings

1. **Scale and AOV**: ~96.5k delivered orders, GMV ~R$15.42M, AOV ~R$159.85.
2. **Categories**: `bed_bath_table` leads in units; `health_beauty` leads in GMV; `watches_gifts` has the highest AOV.
3. **Low retention**: repeat rate is only ~3% by `customer_unique_id`; repeat GMV share is ~5.6%.
4. **Delivery drives reviews**: on-time orders average ~4.3 stars with ~10% bad reviews, while late orders average ~2.3 stars; longer delivery is associated with lower ratings.
5. **RFM**: “at-risk” and “high-potential” segments contribute a large share of GMV and should be prioritized for win-back and repeat-purchase campaigns.
6. **Geographic concentration**: São Paulo (SP) has the most customers and GMV, followed by RJ and MG.

---

## Definitions and caveats

- Payment GMV comes from the order fact `fact_sales_orders.gmv`; category/seller GMV comes from `fact_order_items.item_gmv`. Do not sum both across one-to-many joins.
- Repeat purchase and customer counts use `customer_unique_id`, not the per-order `customer_id`.
- Multiple reviews per order are reduced to the latest one; `has_review = 1` filters unrated orders.
- Delivery time is a fractional day computed from second-level timestamp differences.
- The first and last months are truncated collection windows and must be flagged or excluded in trend interpretation.
- The repository contains no database passwords, keys or personal credentials.

---

## Data and attribution

- Data: [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) on Kaggle; rights belong to Olist/Kaggle.
- The initial business questions and reference notebook come from [Judithokon/olist-ecommerce-sales-data-analysis-using-python](https://github.com/Judithokon/olist-ecommerce-sales-data-analysis-using-python) by Judith Okon. This work extends it with database modeling, cleaning engineering, SQL analytics, RFM/delivery deep dives, Power BI and Streamlit dashboards, and reproducible documentation.
- For learning and portfolio demonstration only, not for commercial use.
