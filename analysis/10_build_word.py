# -*- coding: utf-8 -*-
"""
生成《Olist 巴西电商数据分析项目完整实战手册.docx》。
数据结果表读取 analysis/output/query_results/*.csv，图片读取 analysis/figures。
"""
import sys
from pathlib import Path
import pandas as pd
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

BASE = Path(r"D:\data-analysis-projects\olist")
ANA = BASE / "analysis"
QR = ANA / "output" / "query_results"
FIG = ANA / "figures"
OUTDOC = BASE / "Olist电商数据分析完整操作手册.docx"

doc = Document()

# ---------- 全局字体 ----------
style = doc.styles["Normal"]
style.font.name = "微软雅黑"
style.font.size = Pt(10.5)
style.element.rPr.rFonts.set(qn("w:eastAsia"), "微软雅黑")
for h, sz in [("Heading 1", 16), ("Heading 2", 13), ("Heading 3", 11.5)]:
    st = doc.styles[h]
    st.font.name = "微软雅黑"
    st.element.rPr.rFonts.set(qn("w:eastAsia"), "微软雅黑")
    st.font.size = Pt(sz)
    st.font.color.rgb = RGBColor(0x1F, 0x4E, 0x79)

sec = doc.sections[0]
sec.top_margin = Inches(0.8); sec.bottom_margin = Inches(0.8)
sec.left_margin = Inches(0.85); sec.right_margin = Inches(0.85)

def shade(element, fill="F2F2F2"):
    # 段落(w:p)用 pPr；表格单元格(w:tc)用 tcPr
    if element.tag.endswith("}p"):
        pr = element.get_or_add_pPr()
    else:
        pr = element.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear"); shd.set(qn("w:fill"), fill)
    pr.append(shd)

def h1(t): doc.add_heading(t, level=1)
def h2(t): doc.add_heading(t, level=2)
def p(t, bold=False, size=10.5, color=None):
    par = doc.add_paragraph()
    r = par.add_run(t); r.bold = bold; r.font.size = Pt(size)
    if color: r.font.color.rgb = RGBColor(*color)
    return par

def bullet(t, level=0):
    par = doc.add_paragraph(style="List Bullet" if level == 0 else "List Bullet 2")
    par.add_run(t)
    return par

def numbered(t):
    par = doc.add_paragraph(style="List Number")
    par.add_run(t)
    return par

def code(t):
    par = doc.add_paragraph()
    par.paragraph_format.left_indent = Inches(0.15)
    par.paragraph_format.space_after = Pt(4)
    shade(par._p, "F4F6F8")
    r = par.add_run(t)
    r.font.name = "Consolas"; r.font.size = Pt(9)
    r._element.rPr.rFonts.set(qn("w:eastAsia"), "Consolas")
    return par

def table_df(df, max_rows=12, font=8.5):
    df = df.head(max_rows).copy()
    df = df.astype(object).where(pd.notnull(df), "")
    cols = list(df.columns)[:8]
    t = doc.add_table(rows=1, cols=len(cols))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr = t.rows[0].cells
    for i, c in enumerate(cols):
        hdr[i].text = ""
        run = hdr[i].paragraphs[0].add_run(str(c))
        run.bold = True; run.font.size = Pt(font)
        shade(hdr[i]._tc, "D9E2F3")
    for _, row in df.iterrows():
        cells = t.add_row().cells
        for i, c in enumerate(cols):
            run = cells[i].paragraphs[0].add_run(str(row[c]))
            run.font.size = Pt(font)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t

def csv_table(name, max_rows=12, caption=None):
    fp = QR / name
    if not fp.exists():
        p(f"[未找到结果文件 {name}]", color=(180, 0, 0)); return
    if caption:
        p(caption, bold=True, size=9.5)
    df = pd.read_csv(fp)
    table_df(df, max_rows=max_rows)
    if len(df) > max_rows:
        p(f"（仅展示前 {max_rows} 行，完整 {len(df)} 行见 output/query_results/{name}）", size=8.5, color=(120,120,120))

def pic(path, width=6.3, caption=None):
    if Path(path).exists():
        doc.add_picture(str(path), width=Inches(width))
        doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
        if caption:
            c = p(caption, size=8.5, color=(110,110,110)); c.alignment = WD_ALIGN_PARAGRAPH.CENTER

# ================= 封面 =================
title = doc.add_paragraph()
title.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = title.add_run("Olist 巴西电商多表交易分析\n完整实战操作手册")
r.bold = True; r.font.size = Pt(24); r.font.color.rgb = RGBColor(0x1F,0x4E,0x79)
sub = doc.add_paragraph(); sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
rs = sub.add_run("下载数据 · 清洗 · MySQL 建表与外键 · 数据字典/ER · 12 个业务问题 · RFM 与配送差评 · Power BI 建模")
rs.font.size = Pt(11); rs.font.color.rgb = RGBColor(90,90,90)
meta = doc.add_paragraph(); meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
meta.add_run("\n本机工作目录：D:\\data-analysis-projects\\olist\nMySQL 8：127.0.0.1:3307 / 库 olist　|　Python 虚拟环境：D:\\data-analysis-projects\\.venv\n生成日期：2026-12-28").font.size = Pt(9.5)
doc.add_page_break()

# ================= 0 总览 =================
h1("0. 项目总览与核心结论")
p("本项目以巴西电商平台 Olist 2016-09 至 2018-10 的 9 张脱敏表为对象，完整走一遍数据分析流程。所有脚本均已在本机真实跑通，行数校验、外键、SQL 结果与图表均可复现。")
h2("0.1 数据规模")
table_df(pd.DataFrame([
    ["customers 客户", "99,441", "customer_id 为每单ID，customer_unique_id 才是自然人"],
    ["orders 订单", "99,441", "delivered 96,478；canceled 625；unavailable 609"],
    ["order_items 商品行", "112,650", "联合主键(order_id, order_item_id)"],
    ["order_payments 支付", "103,886", "一单可多笔/分期"],
    ["order_reviews 评价", "100,000", "review_id/order_id 有重复，用代理主键"],
    ["products 商品", "32,951", "610 行无品类；2 个品类翻译缺失已补齐"],
    ["sellers 卖家", "3,095", "主要集中在圣保罗州 SP"],
    ["geolocation 地理", "1,000,163", "同邮编多行；去重 738,332，聚合邮编 19,015"],
    ["category_translation", "71→73", "补齐 pc_gamer 等 2 个品类"],
], columns=["表", "行数", "关键说明"]), max_rows=20)

h2("0.2 关键业务结论（均由 SQL 实跑得到）")
for b in [
    "有效成交 GMV 约 1,542.25 万雷亚尔（delivered 订单、支付口径），有效订单 96,478，平均客单价 AOV=159.85。",
    "销量第一品类是床浴餐桌（bed_bath_table，10,953 件）；GMV 第一是健康美容（health_beauty，141.21 万）。",
    "复购客户仅 2,801 人、占 3.00%，贡献 GMV 的 5.60%；90,557 名客户只下过 1 单，复购体系薄弱。",
    "RFM 中“重要挽留+重要发展”两类高价值单次客户合计约 37.6% 人数、贡献约 68.3% GMV，是召回首要人群。",
    "配送时长与评分负相关（Pearson 约 -0.335）：30 天以上订单差评率 63.6%；延迟送达订单差评率 62.9%，准时单仅 9.5%。",
    "信用卡按金额占 78.34%；取消订单 625 单（取消率 0.63%），涉及支付金额约 14.33 万（多为待结算/退款）。",
    "客户高度集中在圣保罗州（SP，39,156 人、GMV 577 万），其次 RJ、MG。",
]:
    bullet(b)

h2("0.3 脚本执行顺序")
table_df(pd.DataFrame([
    ["1", "analysis/01_profile.py", "数据质量探查，输出 output/01_profile_report.txt"],
    ["2", "analysis/02_clean.py", "清洗并输出 analysis/clean/*.csv"],
    ["3", "analysis/sql/01_schema.sql + 02_foreign_keys.sql", "建表与外键（由导入器自动执行）"],
    ["4", "analysis/03_load_mysql.py", "输入密码后建表、导入、校验、建外键"],
    ["5", "analysis/06_run_sql.py", "建视图并执行 12 问 + RFM/配送 SQL，导出 CSV"],
    ["6", "analysis/08_charts.py", "生成 RFM 与配送差评图"],
    ["7", "analysis/09_powerbi_export.py", "导出 Power BI 星型模型数据"],
    ["附", "analysis/gen_data_dictionary.py", "生成数据字典与 ER 图文档"],
], columns=["顺序", "脚本", "作用"]), max_rows=20)

# ================= 1 下载 =================
h1("1. 第一步：下载数据集")
p("数据已随 Git 仓库下载到 D:\\data-analysis-projects\\olist，9 个 olist_*.csv 与品类翻译表均在根目录，通常无需重新下载。若要在自己电脑复现：")
numbered("Kaggle 原始数据（需免费登录）：https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce ，下载 brazilian-ecommerce.zip 并解压。")
numbered("GitHub 参考仓库（已 clone）：https://github.com/Judithokon/olist-ecommerce-sales-data-analysis-using-python.git")
code('cd /d D:\\data-analysis-projects\ngit clone https://github.com/Judithokon/olist-ecommerce-sales-data-analysis-using-python.git olist')
p("校验：运行探查脚本，应看到 9 张表行数与第 0.1 节一致。")
code('D:\\data-analysis-projects\\.venv\\Scripts\\python.exe analysis\\01_profile.py')

# ================= 2 清洗 =================
h1("2. 第二步：数据处理（清洗规则与实现）")
p("运行 02_clean.py，不修改原始 CSV，结果输出到 analysis/clean/（UTF-8-SIG，Excel 可直接打开）。")
table_df(pd.DataFrame([
    ["邮编", "被 pandas 读成数字会丢失前导 0（如 09790）", "按字符串读取并 zfill(5)"],
    ["日期", "8 个时间列是文本", "to_datetime 解析为标准时间，无法解析置空"],
    ["地理表", "100 万行、同一邮编多行、26 万整行重复", "整行去重得 738,332 行；再按邮编聚合为 19,015 行（均值坐标、众数城市）"],
    ["品类", "610 行无品类；pc_gamer 等 2 个品类无英文翻译", "保留空值；补齐翻译表到 73 项，商品增加英文品类列"],
    ["评价", "review_id 重复 827、order_id 重复 559", "不删业务行；数据库加自增代理键；订单级取最新评价"],
    ["金额", "9 笔 0 元（全额券/取消单）", "属真实记录予以保留；GMV 用 delivered 口径"],
    ["复购键", "customer_id 每单不同", "复购/RFM 一律使用 customer_unique_id"],
], columns=["问题", "探查发现", "处理方式"]), max_rows=20)
code('D:\\data-analysis-projects\\.venv\\Scripts\\python.exe analysis\\02_clean.py')

# ================= 3 建表导入 =================
h1("3. 第三步：建立 SQL 表、关联键并导入")
h2("3.1 启动 MySQL 8（端口 3307）")
p("本机新版 MySQL 为免安装版，服务名 MySQL80；旧版 5.5 仍占用 3306，二者互不影响。若服务未启动，用管理员 PowerShell 执行：")
code('Start-Service MySQL80      # 或在“服务”管理器中启动 MySQL80')
p("若服务启动超时（开机磁盘繁忙时可能出现），可稍后重试，或用控制台方式启动：")
code('D:\\DataDev\\MySQL\\Server80\\bin\\mysqld.exe --defaults-file=D:\\DataDev\\MySQL\\my.ini --console')

h2("3.2 一键建表、导入、建外键")
p("在自己的终端或双击运行后，按提示输入 root 密码（密码不显示、不写入任何文件）：")
code('cd /d D:\\data-analysis-projects\\olist\nD:\\data-analysis-projects\\.venv\\Scripts\\python.exe analysis\\03_load_mysql.py')
p("导入器会：执行 01_schema.sql 重建 10 张表 → 按父表到子表顺序导入 → 逐表 COUNT 与 CSV 校验 → 执行 02_foreign_keys.sql 建立 7 个外键。实跑结果为 10 张表行数全部 OK、7 个外键建立成功。")
table_df(pd.DataFrame([
    ["orders.customer_id → customers.customer_id"],
    ["order_items.order_id → orders.order_id"],
    ["order_items.product_id → products.product_id"],
    ["order_items.seller_id → sellers.seller_id"],
    ["order_payments.order_id → orders.order_id"],
    ["order_reviews.order_id → orders.order_id"],
    ["products.product_category_name → category_translation.product_category_name"],
], columns=["已建立的外键"]), max_rows=10)
p("邮编与地理表仅建索引、不建强制外键：客户/卖家邮编分别有 278/7 个在地理字典中缺失，强制外键会导致约束失败，分析时用 LEFT JOIN。")
p("也可在 DBeaver（127.0.0.1:3307, root）中手动依次执行 sql/01_schema.sql、导入 clean CSV、再执行 02_foreign_keys.sql。")

# ================= 4 字典 ER =================
h1("4. 第四步：数据字典与 ER 关系图")
bullet("完整字段字典：analysis/数据字典.md 与 analysis/output/olist_data_dictionary.csv（含类型、键、可空、中文口径）。")
bullet("ER 图：analysis/ER关系图.md（Mermaid 源码）；仓库自带参考图见项目根目录 Dataset-relationship.png。")
pic(BASE / "Dataset-relationship.png", width=6.0, caption="仓库自带 Olist 表关系参考图")
p("DBeaver 反向工程：选中 olist 库下全部表 → 右键 → ER Diagram（查看图），即可拖动布局并导出 PNG/PDF。")

# ================= 5 十二问 =================
h1("5. 第五步：12 个业务问题（SQL 已实跑）")
p("完整可执行 SQL 见 analysis/sql/04_business_12.sql；为避免一对多 JOIN 金额翻倍，先在 03_views.sql 建立支付聚合、最新评价、订单级与商品行级视图。以下为每问结果（长表仅预览前若干行，完整见 output/query_results）。")

QUESTIONS = [
 ("Q1 总收入及时间变化", "GMV 主口径=delivered 订单支付金额；月度按下单时间。2016-09 仅 1 笔且无支付流水，按 0 处理；首尾月份为数据截断。",
  [("04_02.csv","总收入"),("04_03.csv","月度 GMV/订单（前12行）")],
  "有效 GMV 为 15,422,461.77 雷亚尔，96,478 单；2017 年起整体逐月增长。"),
 ("Q2 订单总数及月度变化", "全部状态订单按下单月统计，并拆分 delivered/canceled/unavailable。",
  [("04_04.csv","月度订单状态（前12行）"),("04_05.csv","状态汇总")],
  "总订单 99,441，其中 delivered 96,478。"),
 ("Q3 最受欢迎品类（销量）", "销量按商品行数（每件一行），关联英文品类。",
  [("04_06.csv","销量 Top10 品类")],
  "bed_bath_table 销量最高（10,953 件）。"),
 ("Q4 平均客单价 AOV 及差异", "总体 AOV=GMV/有效订单；品类客单=品类GMV/含该品类订单数；支付方式按每单金额最大的主支付方式，避免混合支付重复计单。",
  [("04_07.csv","总体 AOV"),("04_08.csv","分品类（前12行）"),("04_09.csv","分主支付方式")],
  "总体 AOV=159.85；手表礼品客单较高（230.09）；信用卡主支付 AOV=166.18。"),
 ("Q5 最活跃卖家", "按有效订单数排名，附销量、GMV 与客户数。",
  [("04_10.csv","卖家 Top10")],
  "头部卖家集中在 SP 州，第一名约 1,819 单。"),
 ("Q6 卖家评分分布及对销售影响", "评分是订单级，先在“订单×卖家”去重再聚合，避免同一订单多商品行把评分重复加权。",
  [("04_11.csv","订单评分分布"),("04_12.csv","卖家评分分层与销售")],
  "5 星占 58.91%；4.0–4.5 分卖家贡献 GMV 最大（约 981 万）；低于 3 分的卖家平均单量与 GMV 明显偏低，但 4.5+ 多为小而美卖家，评分与规模并非简单线性。"),
 ("Q7 复购客户及销售贡献", "必须使用 customer_unique_id；复购=有效订单数≥2。",
  [("04_13.csv","复购汇总"),("04_14.csv","下单频次分布")],
  "复购客户 2,801 人（3.00%），贡献 GMV 864,357.21（5.60%）；90,557 人仅 1 单。"),
 ("Q8 商品评分及对销量影响", "先在“订单×商品”去重评分，再按商品均分分层。",
  [("04_15.csv","商品评分分层")],
  "4.0–4.5 分商品平均销量/GMV 最高；低于 2 分商品平均仅约 1.4 件、GMV 最低。"),
 ("Q9 取消订单及收入影响", "canceled/unavailable 单独统计；其支付金额为下单口径，可能已退款，不计入有效 GMV。",
  [("04_16.csv","取消/不可发货金额"),("04_17.csv","取消率"),("04_18.csv","月度取消（前12行）")],
  "canceled 625 单（0.63%）、涉及 143,255.60；unavailable 609 单、126,479.51；未送达合计约 2.98%。"),
 ("Q10 最常用支付方式", "同时给支付笔数口径与“主支付方式”订单口径（一单可混合支付）。",
  [("04_19.csv","按支付笔数/金额"),("04_20.csv","按主支付订单")],
  "信用卡金额占 78.34%、主支付订单占 75.48%；Boleto 为第二大方式。"),
 ("Q11 收入最高品类与增收建议", "品类 GMV 用商品行 price+freight，并附客单与订单级均分。",
  [("04_21.csv","收入 Top10 品类")],
  "健康美容、手表礼品、床浴餐桌为收入前三；建议对高客单的手表/美妆做组合搭售与复购券，对高销量低客单的床浴品类做关联推荐提客单。"),
 ("Q12 高客户密度地理位置", "按州/城市统计 unique 客户、订单、GMV；州坐标用于地图。",
  [("04_22.csv","州排名（前12）"),("04_23.csv","城市 Top15"),("04_24.csv","州坐标（前12）")],
  "SP 州遥遥领先（39,156 客户、577 万 GMV），圣保罗市为最大城市。"),
]
for i,(t,口径,tables,结论) in enumerate(QUESTIONS, 1):
    h2(t)
    p("口径：" + 口径, size=9.5, color=(90,90,90))
    for fn, cap in tables:
        csv_table(fn, max_rows=12, caption=cap)
    p("结论：" + 结论, bold=True, size=10)

# ================= 6 RFM =================
h1("6. 第六步：RFM 客户分层与配送—差评分析")
p("SQL 见 analysis/sql/05_rfm_delivery.sql（视图 v_rfm_customers、v_delivery_review）；Python 复现与绘图见 08_charts.py。快照日取数据最后购买日次日；R/M 用五分位，F 因高度偏态用业务规则（1单=1分、2单=4分、3单及以上=5分）。")
h2("6.1 RFM 分层结果")
csv_table("05_03.csv", max_rows=10)
pic(FIG / "rfm_segments.png", caption="RFM 各层客户占比与 GMV 占比")
p("解读：重要挽留（高消费但久未购买）22.17% 客户贡献约 40% GMV，重要发展（近期高消费单次）贡献约 28%，是短信/邮件召回与第二单转化的优先人群；真正的复购型客户占比很小。")
h2("6.2 配送时长与差评")
csv_table("05_06.csv", max_rows=8)
csv_table("05_07.csv", max_rows=4)
pic(FIG / "delivery_bad_review.png", caption="配送时长分箱的差评率与平均评分")
p("解读：30 天以上订单差评率约 63.6%；延迟送达差评率 62.9%，而准时/提前仅 9.5%；配送天数与评分相关系数约 -0.335。缩短长尾配送与主动赔付是降低差评的关键。")
p("说明：SQL 用秒级时间差，早期版本按小时取整会使临界分箱有少量订单差异（总数一致），不影响结论；Python 与 SQL 复购、差评等核心数字一致。")

# ================= 7 Power BI =================
h1("7. 第七步：Power BI 建模与可视化")
p("完整点击步骤、关系图与排错见 analysis/powerbi/PowerBI建模指南.md；DAX 见 analysis/powerbi/度量值.dax；建模数据由 09_powerbi_export.py 导出到 analysis/powerbi/data/（无需 MySQL 驱动，直接导入 CSV）。")
h2("7.1 星型模型")
for b in [
    "事实表：fact_sales_orders（订单级，GMV/AOV/复购/配送/差评）、fact_order_items（商品行级，品类/卖家）。",
    "维度表：dim_date、dim_customer、dim_product、dim_seller、dim_state_geo，以及 rfm_customers。",
    "关系：dim_date[DateKey] 1—* 两张事实表；dim_customer/dim_product/dim_seller 分别一对多到对应事实；dim_state_geo 1—* dim_customer。",
]: bullet(b)
h2("7.2 核心度量值（DAX）")
code('GMV = CALCULATE(SUM(fact_sales_orders[gmv]),\n             fact_sales_orders[status]="delivered")\nAOV客单价 = DIVIDE([GMV],[有效订单数])\n复购率 = DIVIDE([复购客户数],[客户数])\n平均配送天数 = CALCULATE(AVERAGE(fact_sales_orders[delivery_days]), ...)\n差评率 = DIVIDE(SUM(is_bad_review), COUNTROWS(...has_review=1))')
p("完整“复购客户数（SUMX+VALUES+上下文转换）、复购GMV、延迟/准时差评率、取消率”等公式请直接复制 度量值.dax。")
h2("7.3 必做图表")
numbered("月度 GMV 柱 + 订单数折线组合图（日期轴用 dim_date[YearMonth]，排除首尾不完整月）。")
numbered("品类 GMV/销量 Top10 条形图（dim_product[category_en]）。")
numbered("客户地图：使用 dim_state_geo 经纬度，大小映射客户数或 GMV，可下钻城市。")
numbered("评价分布柱状图（review_score），并可加配送分箱—差评率组合图。")
numbered("RFM 分层客户数/GMV 条形图（rfm_segment）。")
p("注意：本机尚未安装 Power BI Desktop，且其官方安装包默认位于 C 盘、无法选择 D 盘（约需 2–3GB）。需要安装时可随时告知；在安装前可先用本手册与导出的 CSV、DAX 完成建模预习。")

# ================= 8 复现清单 =================
h1("8. 附：产物清单与一键复现")
table_df(pd.DataFrame([
    ["analysis/01_profile.py", "数据探查"],
    ["analysis/02_clean.py", "数据清洗 → clean/"],
    ["analysis/03_load_mysql.py", "建库建表导入外键（输密码）"],
    ["analysis/06_run_sql.py", "执行视图/12问/RFM SQL → output/query_results/"],
    ["analysis/08_charts.py", "RFM、配送差评图 → figures/"],
    ["analysis/09_powerbi_export.py", "Power BI 星型数据 → powerbi/data/"],
    ["analysis/sql/01_schema.sql", "10 张表 DDL"],
    ["analysis/sql/02_foreign_keys.sql", "7 个外键"],
    ["analysis/sql/03_views.sql", "支付/评价/订单/商品视图"],
    ["analysis/sql/04_business_12.sql", "12 个业务问题"],
    ["analysis/sql/05_rfm_delivery.sql", "RFM 与配送差评"],
    ["analysis/数据字典.md、ER关系图.md", "字典与 Mermaid ER"],
    ["analysis/powerbi/", "Power BI 指南、DAX、星型 CSV"],
], columns=["路径（相对 olist/）", "内容"]), max_rows=20)
p("数据库连接：127.0.0.1:3307，用户 root，库 olist；旧 MySQL 5.5 在 3306，命令行请使用 mysql8 包装或全路径，避免连错实例。")
p("密码安全：密码仅在运行脚本时隐式输入，未写入本手册、脚本或日志；如需在 DBeaver 保存，由你本人在客户端决定。")

doc.save(OUTDOC)
print("SAVED:", OUTDOC, OUTDOC.stat().st_size, "bytes")
