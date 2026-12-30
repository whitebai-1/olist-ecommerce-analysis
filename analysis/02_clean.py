# -*- coding: utf-8 -*-
"""
Olist 数据清洗（不修改原始 CSV，结果输出到 analysis/clean/）。

清洗规则（与数据探查 01_profile.py 的结论一一对应）：
1. 所有 ID、邮编按字符串读取；邮编统一为 5 位（保留前导 0，如 09790）。
2. 订单/评价/物流时间统一解析为标准日期时间，无法解析的置空。
3. 金额、数量、评分等转为数值类型。
4. 地理表一个邮编对应多行经纬度/城市：
   - geolocation.csv 保留“整行去重”后的明细；
   - geolocation_zip.csv 按邮编聚合为一行（经纬度取均值，城市/州取众数）。
5. 品类翻译表补齐官方表缺失的 2 个葡语品类，products 增加英文品类列。
6. 评价表 review_id/order_id 均不唯一：不删除业务行，由数据库增加代理主键；
   订单级“一条订单最新评价”在分析视图/SQL 中处理。
7. 0 元支付多为全额抵扣券(voucher)或取消单的 not_defined，属于真实记录，保留。

运行：
  D:\\data-analysis-projects\\.venv\\Scripts\\python.exe analysis\\02_clean.py
"""
import sys
from pathlib import Path
import pandas as pd

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

BASE = Path(r"D:\data-analysis-projects\olist")
SRC = BASE
DST = BASE / "analysis" / "clean"
DST.mkdir(parents=True, exist_ok=True)

# 官方翻译表缺失的两个品类（按葡语含义补齐英文蛇形命名）
EXTRA_CATEGORY_EN = {
    "pc_gamer": "gaming_pc",
    "portateis_cozinha_e_preparadores_de_alimentos": "portable_kitchen_food_preparators",
}

def zfill5(s: pd.Series) -> pd.Series:
    return s.astype("string").str.strip().str.replace(r"\.0$", "", regex=True).str.zfill(5)

def to_dt(df: pd.DataFrame, cols):
    for c in cols:
        if c in df.columns:
            df[c] = pd.to_datetime(df[c], errors="coerce").dt.strftime("%Y-%m-%d %H:%M:%S")
    return df

def to_num(df: pd.DataFrame, cols, integer=False):
    for c in cols:
        if c in df.columns:
            v = pd.to_numeric(df[c], errors="coerce")
            df[c] = v.astype("Int64") if integer else v
    return df

def save(df: pd.DataFrame, name: str):
    fp = DST / name
    df.to_csv(fp, index=False, encoding="utf-8-sig")
    print(f"  -> {name:32s} {len(df):>8,} rows  {df.shape[1]} cols")

print("读取并清洗 ...")

# 1) 品类翻译（先处理，供 products 关联）
trans = pd.read_csv(SRC / "product_category_name_translation.csv", dtype=str)
add = pd.DataFrame(
    [{"product_category_name": k, "product_category_name_english": v}
     for k, v in EXTRA_CATEGORY_EN.items()]
)
trans = pd.concat([trans, add], ignore_index=True).drop_duplicates("product_category_name")
save(trans, "category_translation.csv")

# 2) 客户
customers = pd.read_csv(SRC / "olist_customers_dataset.csv", dtype=str)
customers["customer_zip_code_prefix"] = zfill5(customers["customer_zip_code_prefix"])
save(customers, "customers.csv")

# 3) 卖家
sellers = pd.read_csv(SRC / "olist_sellers_dataset.csv", dtype=str)
sellers["seller_zip_code_prefix"] = zfill5(sellers["seller_zip_code_prefix"])
save(sellers, "sellers.csv")

# 4) 地理：明细去重 + 邮编聚合
geo = pd.read_csv(SRC / "olist_geolocation_dataset.csv",
                  dtype={"geolocation_zip_code_prefix": str,
                         "geolocation_city": str, "geolocation_state": str})
geo["geolocation_zip_code_prefix"] = zfill5(geo["geolocation_zip_code_prefix"])
geo["geolocation_lat"] = pd.to_numeric(geo["geolocation_lat"], errors="coerce")
geo["geolocation_lng"] = pd.to_numeric(geo["geolocation_lng"], errors="coerce")
geo = geo.drop_duplicates()
save(geo, "geolocation.csv")

def _mode(s: pd.Series):
    m = s.mode(dropna=True)
    return m.iloc[0] if len(m) else (s.dropna().iloc[0] if s.notna().any() else None)

geo_zip = (geo.groupby("geolocation_zip_code_prefix", as_index=False)
              .agg(geolocation_lat=("geolocation_lat", "mean"),
                   geolocation_lng=("geolocation_lng", "mean"),
                   geolocation_city=("geolocation_city", _mode),
                   geolocation_state=("geolocation_state", _mode)))
geo_zip["geolocation_lat"] = geo_zip["geolocation_lat"].round(6)
geo_zip["geolocation_lng"] = geo_zip["geolocation_lng"].round(6)
save(geo_zip, "geolocation_zip.csv")

# 5) 商品
products = pd.read_csv(SRC / "olist_products_dataset.csv", dtype={"product_id": str,
                                                                   "product_category_name": str})
products = to_num(products, [
    "product_name_lenght", "product_description_lenght", "product_photos_qty",
    "product_weight_g", "product_length_cm", "product_height_cm", "product_width_cm"
], integer=True)
products = products.merge(trans, on="product_category_name", how="left")
# 无品类的 610 行保持空；若仍有非空品类匹配不上，直接用葡语原名兜底，保证不丢行
mask = products["product_category_name"].notna() & products["product_category_name_english"].isna()
products.loc[mask, "product_category_name_english"] = products.loc[mask, "product_category_name"]
save(products, "products.csv")
unmatched = products.loc[products["product_category_name"].notna()
                         & products["product_category_name_english"].isna()]
print(f"     品类为空行数={int(products['product_category_name'].isna().sum())}, "
      f"仍无英文名行数={len(unmatched)}")

# 6) 订单
orders = pd.read_csv(SRC / "olist_orders_dataset.csv", dtype=str)
orders = to_dt(orders, [
    "order_purchase_timestamp", "order_approved_at", "order_delivered_carrier_date",
    "order_delivered_customer_date", "order_estimated_delivery_date"])
save(orders, "orders.csv")

# 7) 订单商品明细
items = pd.read_csv(SRC / "olist_order_items_dataset.csv",
                    dtype={"order_id": str, "product_id": str, "seller_id": str})
items["order_item_id"] = pd.to_numeric(items["order_item_id"], errors="coerce").astype("Int64")
items = to_dt(items, ["shipping_limit_date"])
items = to_num(items, ["price", "freight_value"])
save(items, "order_items.csv")

# 8) 支付
payments = pd.read_csv(SRC / "olist_order_payments_dataset.csv", dtype={"order_id": str})
payments["payment_sequential"] = pd.to_numeric(payments["payment_sequential"], errors="coerce").astype("Int64")
payments["payment_installments"] = pd.to_numeric(payments["payment_installments"], errors="coerce").astype("Int64")
payments = to_num(payments, ["payment_value"])
save(payments, "order_payments.csv")

# 9) 评价（保留全部行；代理键由数据库自增）
reviews = pd.read_csv(SRC / "olist_order_reviews_dataset.csv", dtype=str)
reviews["review_score"] = pd.to_numeric(reviews["review_score"], errors="coerce").astype("Int64")
reviews = to_dt(reviews, ["review_creation_date", "review_answer_timestamp"])
save(reviews, "order_reviews.csv")

print("\n清洗完成，输出目录：", DST)
print("说明：评价表重复业务键未删除，订单级去重放在 SQL 视图；地理明细已整行去重并额外提供邮编聚合表。")
