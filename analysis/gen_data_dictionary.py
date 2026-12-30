# -*- coding: utf-8 -*-
"""
生成 Olist 中文数据字典（Markdown + CSV）与 Mermaid ER 关系图。
字段与 analysis/sql/01_schema.sql 完全对应。
运行：python analysis/gen_data_dictionary.py
"""
import csv
from pathlib import Path

BASE = Path(r"D:\data-analysis-projects\olist")
OUT = BASE / "analysis"

# 每张表：中文名、说明、字段(列, 类型, 键, 可空, 中文含义/口径)
TABLES = [
    ("category_translation", "品类翻译表", "葡语品类名 -> 英语品类名（已补齐 pc_gamer 等 2 个缺失品类，共 73 行）。", [
        ("product_category_name", "VARCHAR(100)", "PK", "否", "葡语品类名"),
        ("product_category_name_english", "VARCHAR(100)", "", "否", "英语品类名，分析与可视化统一用它"),
    ]),
    ("customers", "客户表", "一行一个 customer_id（一次下单身份）；同一自然人的多个订单共用 customer_unique_id。", [
        ("customer_id", "CHAR(32)", "PK", "否", "客户在“某一笔订单”上的ID，每单不同，关联 orders.customer_id"),
        ("customer_unique_id", "CHAR(32)", "IDX", "否", "客户唯一ID，复购/RFM 必须用它"),
        ("customer_zip_code_prefix", "CHAR(5)", "IDX", "是", "邮编前缀（5位文本，保留前导0）"),
        ("customer_city", "VARCHAR(100)", "", "是", "客户城市"),
        ("customer_state", "CHAR(2)", "IDX", "是", "客户所在州（巴西州缩写）"),
    ]),
    ("sellers", "卖家表", "一行一个卖家。", [
        ("seller_id", "CHAR(32)", "PK", "否", "卖家ID"),
        ("seller_zip_code_prefix", "CHAR(5)", "IDX", "是", "卖家邮编前缀"),
        ("seller_city", "VARCHAR(100)", "", "是", "卖家城市"),
        ("seller_state", "CHAR(2)", "IDX", "是", "卖家州"),
    ]),
    ("geolocation", "地理明细表", "一个邮编对应多行坐标/城市（原始百万行，已整行去重为 738,332 行）；无单一主键。", [
        ("geolocation_zip_code_prefix", "CHAR(5)", "IDX", "否", "邮编前缀"),
        ("geolocation_lat", "DECIMAL(10,6)", "", "是", "纬度"),
        ("geolocation_lng", "DECIMAL(10,6)", "", "是", "经度"),
        ("geolocation_city", "VARCHAR(100)", "", "是", "城市（同一邮编可能有多种拼写）"),
        ("geolocation_state", "CHAR(2)", "", "是", "州"),
    ]),
    ("geolocation_zip", "地理邮编聚合维度", "按邮编聚合为一行（19,015 行），经纬度取均值、城市/州取众数；地图可视化用它。", [
        ("geolocation_zip_code_prefix", "CHAR(5)", "PK", "否", "邮编前缀"),
        ("geolocation_lat", "DECIMAL(10,6)", "", "是", "平均纬度"),
        ("geolocation_lng", "DECIMAL(10,6)", "", "是", "平均经度"),
        ("geolocation_city", "VARCHAR(100)", "", "是", "代表城市（众数）"),
        ("geolocation_state", "CHAR(2)", "", "是", "代表州（众数）"),
    ]),
    ("products", "商品表", "一行一个商品；610 个商品无品类等属性，属原始缺失，保留为空。", [
        ("product_id", "CHAR(32)", "PK", "否", "商品ID"),
        ("product_category_name", "VARCHAR(100)", "FK/IDX", "是", "葡语品类名，关联 category_translation"),
        ("product_name_lenght", "INT", "", "是", "商品名长度（原数据拼写为 lenght）"),
        ("product_description_lenght", "INT", "", "是", "商品描述长度"),
        ("product_photos_qty", "INT", "", "是", "商品图片数量"),
        ("product_weight_g", "INT", "", "是", "重量（克）"),
        ("product_length_cm", "INT", "", "是", "长（厘米）"),
        ("product_height_cm", "INT", "", "是", "高（厘米）"),
        ("product_width_cm", "INT", "", "是", "宽（厘米）"),
        ("product_category_name_english", "VARCHAR(100)", "IDX", "是", "英语品类名（清洗时关联/补齐）"),
    ]),
    ("orders", "订单主表", "一行一个订单（99,441）；order_status='delivered' 为有效成交（96,478）。", [
        ("order_id", "CHAR(32)", "PK", "否", "订单ID"),
        ("customer_id", "CHAR(32)", "FK/IDX", "否", "下单客户ID，关联 customers"),
        ("order_status", "VARCHAR(20)", "IDX", "是", "状态：delivered/shipped/canceled/unavailable 等"),
        ("order_purchase_timestamp", "DATETIME", "IDX", "是", "下单时间（趋势分析时间轴）"),
        ("order_approved_at", "DATETIME", "", "是", "支付批准时间"),
        ("order_delivered_carrier_date", "DATETIME", "", "是", "交付物流商时间"),
        ("order_delivered_customer_date", "DATETIME", "", "是", "客户签收时间（计算配送时长）"),
        ("order_estimated_delivery_date", "DATETIME", "", "是", "预计送达时间（计算是否延迟）"),
    ]),
    ("order_items", "订单商品明细表", "一行一个订单商品行（112,650）；一单可多行，金额=price+freight。", [
        ("order_id", "CHAR(32)", "PK部分/FK", "否", "订单ID，关联 orders"),
        ("order_item_id", "INT", "PK部分", "否", "订单内行号，与 order_id 组成联合主键"),
        ("product_id", "CHAR(32)", "FK/IDX", "否", "商品ID，关联 products"),
        ("seller_id", "CHAR(32)", "FK/IDX", "否", "卖家ID，关联 sellers"),
        ("shipping_limit_date", "DATETIME", "", "是", "发货截止时间"),
        ("price", "DECIMAL(12,2)", "", "是", "商品金额（不含运费）"),
        ("freight_value", "DECIMAL(12,2)", "", "是", "运费（0 表示免运费，属正常）"),
    ]),
    ("order_payments", "订单支付表", "一行一笔支付（103,886）；一单可多笔（代金券+信用卡）或分期，GMV 主口径来源。", [
        ("order_id", "CHAR(32)", "PK部分/FK", "否", "订单ID，关联 orders"),
        ("payment_sequential", "INT", "PK部分", "否", "支付序号，与 order_id 组成联合主键"),
        ("payment_type", "VARCHAR(20)", "IDX", "是", "credit_card/boleto/voucher/debit_card 等"),
        ("payment_installments", "INT", "", "是", "分期数"),
        ("payment_value", "DECIMAL(12,2)", "", "是", "本笔支付金额；0 多为全额券抵扣或取消单"),
    ]),
    ("order_reviews", "订单评价表", "一行一条评价（100,000）；review_id 与 order_id 均有重复，故新增代理主键。", [
        ("review_row_id", "BIGINT AUTO_INCREMENT", "PK", "否", "代理主键（导入时自增）"),
        ("review_id", "CHAR(32)", "IDX", "是", "评价ID（可重复：同一评价可能挂多个订单）"),
        ("order_id", "CHAR(32)", "FK/IDX", "否", "订单ID，关联 orders"),
        ("review_score", "TINYINT", "IDX", "是", "评分 1-5；差评通常取 <=2"),
        ("review_comment_title", "TEXT", "", "是", "评价标题（大量为空）"),
        ("review_comment_message", "TEXT", "", "是", "评价内容（大量为空）"),
        ("review_creation_date", "DATETIME", "", "是", "评价创建时间"),
        ("review_answer_timestamp", "DATETIME", "", "是", "评价回复/更新时间（一单多评时取最新）"),
    ]),
]

# 外键关系（强约束）
FK_RELATIONS = [
    ("orders", "customer_id", "customers", "customer_id", "一个客户身份可下多个订单"),
    ("order_items", "order_id", "orders", "order_id", "一个订单包含多个商品行"),
    ("order_items", "product_id", "products", "product_id", "一个商品可出现在多个商品行"),
    ("order_items", "seller_id", "sellers", "seller_id", "一个卖家可卖出多个商品行"),
    ("order_payments", "order_id", "orders", "order_id", "一个订单可有多笔支付"),
    ("order_reviews", "order_id", "orders", "order_id", "一个订单可有多条评价"),
    ("products", "product_category_name", "category_translation", "product_category_name", "品类字典映射（商品品类允许为空）"),
]

# 逻辑关联（不建强制外键，说明原因）
LOGICAL_RELATIONS = [
    ("customers.customer_zip_code_prefix", "geolocation_zip.geolocation_zip_code_prefix",
     "邮编字典存在 278 个客户邮编缺失，仅建索引、不建强制外键；分析时 LEFT JOIN。"),
    ("sellers.seller_zip_code_prefix", "geolocation_zip.geolocation_zip_code_prefix",
     "仅 7 个卖家邮编缺失，同样只做逻辑关联。"),
]

def write_csv():
    fp = OUT / "output" / "olist_data_dictionary.csv"
    fp.parent.mkdir(parents=True, exist_ok=True)
    with fp.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["表名", "表中文名", "字段名", "数据类型", "键/索引", "允许空", "字段含义与口径"])
        for t, cn, desc, cols in TABLES:
            for name, dtype, key, nullable, mean in cols:
                w.writerow([t, cn, name, dtype, key, nullable, mean])
    return fp

def write_markdown():
    lines = []
    lines.append("# Olist 巴西电商数据字典\n")
    lines.append("> 库名 `olist`，MySQL 8 端口 3307，字符集 utf8mb4。共 10 张表（9 张原始表 + 1 张邮编聚合维度表）。\n")
    lines.append("## 表清单\n")
    lines.append("| 表名 | 中文名 | 说明 |")
    lines.append("|---|---|---|")
    for t, cn, desc, _ in TABLES:
        lines.append(f"| `{t}` | {cn} | {desc} |")
    lines.append("")

    lines.append("## 强制外键关系\n")
    lines.append("| 子表.外键 | 父表.主键 | 关系 | 基数说明 |")
    lines.append("|---|---|---|---|")
    for child, ck, parent, pk, rel in FK_RELATIONS:
        lines.append(f"| `{child}.{ck}` | `{parent}.{pk}` | {child}→{parent} | {rel} |")
    lines.append("")

    lines.append("## 逻辑关联（仅索引，不建强制外键）\n")
    for a, b, why in LOGICAL_RELATIONS:
        lines.append(f"- `{a}` ↔ `{b}`：{why}")
    lines.append("")

    for t, cn, desc, cols in TABLES:
        lines.append(f"## {t}（{cn}）\n")
        lines.append(desc + "\n")
        lines.append("| 字段 | 类型 | 键/索引 | 允许空 | 含义与口径 |")
        lines.append("|---|---|---|---|---|")
        for name, dtype, key, nullable, mean in cols:
            lines.append(f"| `{name}` | {dtype} | {key} | {nullable} | {mean} |")
        lines.append("")

    fp = OUT / "数据字典.md"
    fp.write_text("\n".join(lines), encoding="utf-8")
    return fp

def write_er_mermaid():
    # 仅列主键/外键，保持图可读
    m = []
    m.append("# Olist ER 关系图\n")
    m.append("## Mermaid ER 图（可在 VS Code Mermaid 插件 / Typora / <https://mermaid.live> 渲染）\n")
    m.append("```mermaid")
    m.append("erDiagram")
    m.append('  category_translation ||--o{ products : "品类映射"')
    m.append('  customers ||--o{ orders : "下单"')
    m.append('  orders ||--|{ order_items : "包含商品行"')
    m.append('  orders ||--|{ order_payments : "支付"')
    m.append('  orders ||--o{ order_reviews : "评价"')
    m.append('  products ||--o{ order_items : "被购买"')
    m.append('  sellers ||--o{ order_items : "售出"')
    m.append('  geolocation_zip ||..o{ customers : "邮编逻辑关联"')
    m.append('  geolocation_zip ||..o{ sellers : "邮编逻辑关联"')
    m.append("")
    m.append("  customers {")
    m.append("    char(32) customer_id PK")
    m.append("    char(32) customer_unique_id")
    m.append("    char(5) customer_zip_code_prefix")
    m.append("    char(2) customer_state")
    m.append("  }")
    m.append("  orders {")
    m.append("    char(32) order_id PK")
    m.append("    char(32) customer_id FK")
    m.append("    varchar order_status")
    m.append("    datetime order_purchase_timestamp")
    m.append("    datetime order_delivered_customer_date")
    m.append("  }")
    m.append("  order_items {")
    m.append("    char(32) order_id PK,FK")
    m.append("    int order_item_id PK")
    m.append("    char(32) product_id FK")
    m.append("    char(32) seller_id FK")
    m.append("    decimal price")
    m.append("    decimal freight_value")
    m.append("  }")
    m.append("  order_payments {")
    m.append("    char(32) order_id PK,FK")
    m.append("    int payment_sequential PK")
    m.append("    varchar payment_type")
    m.append("    decimal payment_value")
    m.append("  }")
    m.append("  order_reviews {")
    m.append("    bigint review_row_id PK")
    m.append("    char(32) review_id")
    m.append("    char(32) order_id FK")
    m.append("    tinyint review_score")
    m.append("  }")
    m.append("  products {")
    m.append("    char(32) product_id PK")
    m.append("    varchar product_category_name FK")
    m.append("    varchar product_category_name_english")
    m.append("  }")
    m.append("  sellers {")
    m.append("    char(32) seller_id PK")
    m.append("    char(5) seller_zip_code_prefix")
    m.append("    char(2) seller_state")
    m.append("  }")
    m.append("  category_translation {")
    m.append("    varchar product_category_name PK")
    m.append("    varchar product_category_name_english")
    m.append("  }")
    m.append("  geolocation_zip {")
    m.append("    char(5) geolocation_zip_code_prefix PK")
    m.append("    decimal geolocation_lat")
    m.append("    decimal geolocation_lng")
    m.append("    char(2) geolocation_state")
    m.append("  }")
    m.append("```\n")
    m.append("## 在 DBeaver 中生成可交互 ER 图\n")
    m.append("1. 左侧数据库导航展开 `olist` → 表，选中全部 10 张表（点第一张，Shift+点最后一张）。")
    m.append("2. 右键 → **ER 图 / View Diagram**（或按 `Ctrl+Shift+D` 类快捷键，版本不同菜单名为“ER Diagram”）。")
    m.append("3. 可拖动表布局；实线为已建外键，邮编虚线关系因未建强制外键不会自动连线，属正常。")
    m.append("4. 用右上角导出按钮可导出 PNG/PDF。仓库自带的参考图为项目根目录 `Dataset-relationship.png`。\n")
    m.append("> 基数读法：`||--o{` 表示“一（必选）对零或多”；`||--|{` 表示“一对多且子表至少一条”。")
    fp = OUT / "ER关系图.md"
    fp.write_text("\n".join(m), encoding="utf-8")
    return fp

if __name__ == "__main__":
    c = write_csv()
    md = write_markdown()
    er = write_er_mermaid()
    print("CSV :", c)
    print("字典:", md)
    print("ER  :", er)
