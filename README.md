**简体中文** | [English](README.en.md)

# Olist 巴西电商多表交易数据分析

> 从 9 张原始 CSV 到 MySQL 星型模型、12 个业务问题、RFM 与配送差评专题，再到 Power BI 与 Streamlit 看板的**端到端数据分析项目**。

数据为巴西电商平台 Olist 2016-09 至 2018-10 的匿名订单数据（约 9.9 万笔订单、11.3 万条商品行），来自 Kaggle 公开数据集。

[![Streamlit App](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://whitebai-1-olist-ecommerce-analysis-dashboardapp-cncpmw.streamlit.app/)

**🔗 在线交互看板**：<https://whitebai-1-olist-ecommerce-analysis-dashboardapp-cncpmw.streamlit.app/>
（免费实例空闲会休眠，首次打开约需 30–60 秒唤醒并自动下载数据包，无需安装任何环境。）

---

## 一、项目亮点

- **完整分析链路**：数据探查 → 清洗 → MySQL 建模（10 表 + 7 外键 + 视图）→ 12 个业务问题 SQL → RFM 客户分层与配送差评专题 → Power BI / Streamlit 可视化。
- **口径严谨**：支付口径 GMV 与商品行口径分离；复购按 `customer_unique_id`；评价一单多条时取最新；日期/配送时长精确到秒；首尾截断月单独标注。
- **可复现**：提供清洗、导入、SQL 执行、图表与看板导出脚本，数据库密码通过交互输入/环境变量传入，**不写入代码与仓库**。
- **双看板交付**：
  - `olist数据看板.pbix`：Power BI 星型模型 + DAX 度量值；
  - `dashboard/`：基于 Streamlit + Plotly 的可交互中文看板，无需 MySQL 即可运行。

### 核心结论（delivered 有效订单口径）

| 指标 | 数值 |
| --- | --- |
| GMV（支付口径） | R$ 15,422,461.77 |
| 客单价 AOV | R$ 159.85 |
| 复购率（按 unique 客户，≥2 单） | 约 3.00% |
| 平均配送时长 | 约 12.6 天 |
| 配送与评分 | 延迟订单差评率显著升高；配送 30 天以上订单差评率超过 60% |
| RFM | “重要挽留 + 重要发展”两类客户合计贡献约六成以上 GMV |

---

## 二、目录结构

```
olist/
├── *.csv                         # 【不入库】Kaggle 原始 9 张表，需自行下载
├── Olist Data Analysis.ipynb     # 上游参考 Notebook（EDA 与 12 问原型）
├── olist数据看板.pbix             # Power BI 报表文件（含模型与图表）
├── Sales Analysis Dashboard.pdf  # 看板导出 PDF
├── Olist分析脚本与结果.zip         # 脚本、SQL、图表与结果打包
├── dashboard/                    # Streamlit 交互看板（app.py + 启动脚本 + 说明）
└── analysis/
    ├── 01_profile.py             # 数据质量探查
    ├── 02_clean.py               # 清洗与标准化，输出 clean/
    ├── 03_load_mysql.py          # 按父→子顺序导入 MySQL（密码交互输入）
    ├── 06_run_sql.py             # 批量执行 SQL 并导出结果 CSV
    ├── 08_charts.py              # RFM、配送差评图表
    ├── 09_powerbi_export.py      # 导出 Power BI 星型模型 CSV
    ├── 10_build_word.py          # 生成 Word 完整操作手册
    ├── sql/
    │   ├── 01_schema.sql         # 建表（InnoDB / utf8mb4 / 索引）
    │   ├── 02_foreign_keys.sql   # 外键与关联键
    │   ├── 03_views.sql          # 订单/商品/评价聚合视图
    │   ├── 04_business_12.sql    # 12 个业务问题
    │   └── 05_rfm_delivery.sql   # RFM 分层与配送—差评分析
    ├── powerbi/
    │   ├── PowerBI建模指南.md     # 建模、4 张必做图与看板搭建步骤
    │   ├── PowerBI-MCP配置说明.md # 微软官方 Power BI MCP 接入
    │   ├── 度量值.dax             # GMV/AOV/复购率/差评率等 DAX
    │   └── data/                 # 【不入库】导出的星型 CSV，由脚本生成
    ├── output/                   # 探查报告、SQL 结果、图表摘要
    │   └── query_results/        # 入库保留的小型查询结果（28 个 CSV）
    ├── figures/                  # RFM、配送差评等图表 PNG
    ├── 数据字典.md / ER关系图.md
    └── clean/                    # 【不入库】清洗后 CSV，由脚本生成
```

---

## 三、快速开始

### 1. 获取数据

从 Kaggle 下载 **Brazilian E-Commerce Public Dataset by Olist** 的 9 个 CSV，放到仓库根目录（与本 README 同级）：

<https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce>

### 2. Python 环境

推荐 Python 3.10+，依赖：

```powershell
pip install pandas numpy matplotlib sqlalchemy pymysql python-dotenv streamlit plotly openpyxl
# 生成 Word 手册时额外需要
pip install python-docx
```

### 3. 数据探查与清洗

```powershell
python analysis/01_profile.py     # 输出数据质量报告到 analysis/output/
python analysis/02_clean.py       # 输出清洗结果到 analysis/clean/
```

### 4. （可选）导入 MySQL 并执行 SQL

本机使用独立的 MySQL 8.0 实例（端口 `3307`，与旧版 5.5 的 `3306` 共存）：

```powershell
# 先在 MySQL 中执行建表与外键
mysql -h 127.0.0.1 -P 3307 -u root -p olist < analysis/sql/01_schema.sql
mysql -h 127.0.0.1 -P 3307 -u root -p olist < analysis/sql/02_foreign_keys.sql

# 导入数据（运行时交互输入密码，或设置环境变量 OLIST_MYSQL_PWD）
python analysis/03_load_mysql.py

# 执行视图、12 个业务问题、RFM 与配送分析并导出结果
python analysis/06_run_sql.py
```

> 也可以不使用 MySQL：清洗后的 CSV 可直接用 DuckDB / pandas 查询，或进入下一步看板。

### 5. 运行 Streamlit 看板

看板直接读取 `analysis/powerbi/data/` 下的星型 CSV，无需数据库。若该目录为空，先运行：

```powershell
python analysis/09_powerbi_export.py
```

然后启动：

```powershell
cd dashboard
python -m streamlit run app.py
```

或在 Windows 上双击 `dashboard/启动看板.bat`，浏览器打开 <http://localhost:8501>。

### 6. Power BI 看板

1. 打开 Power BI Desktop，按 `analysis/powerbi/PowerBI建模指南.md` 导入 `analysis/powerbi/data/` 中的 CSV；
2. 建立日期、客户、商品、卖家、地理维度关系；
3. 粘贴 `analysis/powerbi/度量值.dax` 中的度量值；
4. 按指南完成月度趋势、品类 Top10、州地图、评价分布 4 张核心图与 KPI 看板。

---

## 四、主要分析结论

1. **规模与客单**：有效订单约 9.65 万笔，GMV 约 1,542 万雷亚尔，AOV 约 159.85。
2. **品类结构**：`bed_bath_table` 销量最高，`health_beauty` GMV 第一，`watches_gifts` 客单价领先。
3. **复购偏低**：按 `customer_unique_id` 计算复购率仅约 3%，复购 GMV 占比约 5.6%。
4. **配送驱动差评**：准时订单平均评分约 4.3、差评率约 10%；延迟订单均分约 2.3、差评率显著抬升，配送时长与评分呈负相关。
5. **客户分层**：RFM 中“重要挽留/重要发展”客户人数占比不高，但贡献主要 GMV，是召回与复购运营的优先人群。
6. **地域集中**：圣保罗州客户与 GMV 占比最高，RJ、MG 次之。

---

## 五、数据口径与注意事项

- GMV 支付口径来自订单事实 `fact_sales_orders.gmv`；品类/卖家口径来自商品行 `fact_order_items.item_gmv`，二者不能跨表重复相加。
- 复购、客户数均使用 `customer_unique_id`，而非每单变化的 `customer_id`。
- 评价表同一订单可能有多条，分析时按评价时间取最新一条，并以 `has_review = 1` 过滤未评价订单。
- 配送时长为秒级时间差换算的浮点天数；延迟比较使用预计送达日期。
- 数据末端月份为采集截断月，趋势解读时需排除或加注。
- 仓库**不包含**任何数据库密码、密钥与个人凭据。

---

## 六、数据与代码来源声明

- 原始数据：Kaggle [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce)，版权与使用条款归 Olist/Kaggle 所有。
- 初始业务问题与参考 Notebook 来自开源项目 [Judithokon/olist-ecommerce-sales-data-analysis-using-python](https://github.com/Judithokon/olist-ecommerce-sales-data-analysis-using-python)（作者 Judith Okon），并在原仓库基础上进行了完整的数据库建模、清洗工程、SQL 分析、RFM/配送专题、Power BI 与 Streamlit 看板及操作文档二次开发。
- 本仓库仅用于学习与求职作品展示，不用于商业用途；如涉及版权问题请联系处理。
