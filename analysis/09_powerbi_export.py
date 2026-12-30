# -*- coding: utf-8 -*-
"""
导出 Power BI 星型模型 CSV 到 analysis/powerbi/data/。
Power BI Desktop 用“获取数据 -> 文件夹/CSV”导入本目录即可，无需 MySQL 驱动。

表：
  dim_date            连续日期表（也可改用指南中的 DAX 日期表）
  dim_customer        客户维度（含州平均坐标，供地图）
  dim_product         商品维度（英文品类）
  dim_seller          卖家维度
  dim_state_geo       州级坐标
  fact_sales_orders   订单级销售事实（一行一单，GMV/AOV/复购/配送/差评）
  fact_order_items    商品行级事实（品类/卖家拆解，金额=price+freight）
"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

BASE = Path(r"D:\data-analysis-projects\olist")
CLEAN = BASE / "analysis" / "clean"
DST = BASE / "analysis" / "powerbi" / "data"
DST.mkdir(parents=True, exist_ok=True)

def save(df, name):
    df.to_csv(DST / name, index=False, encoding="utf-8-sig")
    print(f"  {name:24s} {len(df):>8,} 行  {df.shape[1]} 列")

orders = pd.read_csv(CLEAN / "orders.csv", parse_dates=[
    "order_purchase_timestamp", "order_delivered_customer_date",
    "order_estimated_delivery_date"])
customers = pd.read_csv(CLEAN / "customers.csv", dtype=str)
sellers = pd.read_csv(CLEAN / "sellers.csv", dtype=str)
products = pd.read_csv(CLEAN / "products.csv", dtype={"product_id": str})
items = pd.read_csv(CLEAN / "order_items.csv")
payments = pd.read_csv(CLEAN / "order_payments.csv")
reviews = pd.read_csv(CLEAN / "order_reviews.csv", parse_dates=["review_answer_timestamp"])
geo_zip = pd.read_csv(CLEAN / "geolocation_zip.csv", dtype=str)
geo_zip["geolocation_lat"] = pd.to_numeric(geo_zip["geolocation_lat"], errors="coerce")
geo_zip["geolocation_lng"] = pd.to_numeric(geo_zip["geolocation_lng"], errors="coerce")

# ---------- 日期表 ----------
d0 = pd.Timestamp("2016-09-01")
d1 = pd.Timestamp("2018-10-31")
dates = pd.date_range(d0, d1, freq="D")
dim_date = pd.DataFrame({
    "DateKey": dates.strftime("%Y%m%d").astype(int),
    "Date": dates.strftime("%Y-%m-%d"),
    "Year": dates.year,
    "Quarter": "Q" + dates.quarter.astype(str),
    "Month": dates.month,
    "MonthName": dates.strftime("%B"),
    "YearMonth": dates.strftime("%Y-%m"),
    "YearMonthSort": dates.strftime("%Y%m").astype(int),
    "Weekday": dates.day_name(),
})
save(dim_date, "dim_date.csv")

# ---------- 州坐标 ----------
c_geo = customers.merge(
    geo_zip[["geolocation_zip_code_prefix", "geolocation_lat", "geolocation_lng"]],
    left_on="customer_zip_code_prefix", right_on="geolocation_zip_code_prefix", how="left")
state_geo = (c_geo.groupby("customer_state", as_index=False)
                  .agg(lat=("geolocation_lat", "mean"),
                       lng=("geolocation_lng", "mean"))
                  .rename(columns={"customer_state": "state"}))
save(state_geo, "dim_state_geo.csv")

# ---------- 客户维度 ----------
dim_customer = (customers[["customer_id", "customer_unique_id", "customer_city",
                           "customer_state", "customer_zip_code_prefix"]]
                .rename(columns={"customer_city": "city", "customer_state": "state",
                                 "customer_zip_code_prefix": "zip"}))
dim_customer = dim_customer.merge(state_geo, on="state", how="left")
save(dim_customer, "dim_customer.csv")

# ---------- 商品 / 卖家维度 ----------
dim_product = products[["product_id", "product_category_name_english",
                       "product_category_name", "product_weight_g"]].rename(
    columns={"product_category_name_english": "category_en",
             "product_category_name": "category_pt",
             "product_weight_g": "weight_g"})
save(dim_product, "dim_product.csv")
dim_seller = sellers.rename(columns={
    "seller_zip_code_prefix": "zip", "seller_city": "city", "seller_state": "state"})
save(dim_seller, "dim_seller.csv")

# ---------- 支付聚合 + 主支付方式 ----------
payments["rn"] = (payments.sort_values(["payment_value", "payment_sequential"],
                                      ascending=[False, True])
                         .groupby("order_id").cumcount() + 1)
pay_agg = payments.groupby("order_id", as_index=False).agg(
    pay_value=("payment_value", "sum"),
    main_payment_type=("payment_type", lambda s: None))
main_type = payments[payments["rn"] == 1][["order_id", "payment_type"]].rename(
    columns={"payment_type": "main_payment_type"})
pay_agg = pay_agg.drop(columns=["main_payment_type"]).merge(main_type, on="order_id", how="left")

# ---------- 最新评价 ----------
reviews = reviews.sort_values("review_answer_timestamp")
latest_rev = reviews.drop_duplicates("order_id", keep="last")[["order_id", "review_score"]]

# ---------- 订单级事实 ----------
f = (orders.merge(customers[["customer_id", "customer_unique_id"]], on="customer_id", how="left")
           .merge(pay_agg, on="order_id", how="left")
           .merge(latest_rev, on="order_id", how="left"))
f["purchase_date"] = f["order_purchase_timestamp"].dt.strftime("%Y-%m-%d")
f["DateKey"] = f["order_purchase_timestamp"].dt.strftime("%Y%m%d").astype("Int64")
f["delivery_days"] = (
    (f["order_delivered_customer_date"] - f["order_purchase_timestamp"])
    .dt.total_seconds() / 86400).round(3)
f["delay_days"] = (
    f["order_delivered_customer_date"].dt.normalize()
    - f["order_estimated_delivery_date"].dt.normalize()).dt.days
f["is_bad_review"] = np.where(f["review_score"].notna(),
                              (f["review_score"] <= 2).astype(int), np.nan)
f["has_review"] = f["review_score"].notna().astype(int)

fact_sales = f[[
    "order_id", "customer_id", "customer_unique_id", "DateKey", "purchase_date",
    "order_status", "pay_value", "main_payment_type",
    "delivery_days", "delay_days", "review_score", "is_bad_review", "has_review",
]].rename(columns={"order_status": "status", "pay_value": "gmv"})
save(fact_sales, "fact_sales_orders.csv")

# ---------- 商品行级事实 ----------
fi = (items.merge(orders[["order_id", "customer_id", "order_status",
                          "order_purchase_timestamp"]], on="order_id", how="left")
           .merge(products[["product_id", "product_category_name_english"]],
                  on="product_id", how="left"))
fi["DateKey"] = fi["order_purchase_timestamp"].dt.strftime("%Y%m%d").astype("Int64")
fi["item_gmv"] = (fi["price"] + fi["freight_value"]).round(2)
fact_items = fi[[
    "order_id", "order_item_id", "product_id", "seller_id", "customer_id", "DateKey",
    "order_status", "price", "freight_value", "item_gmv",
    "product_category_name_english",
]].rename(columns={"order_status": "status",
                   "product_category_name_english": "category_en"})
save(fact_items, "fact_order_items.csv")

print("\nPower BI 星型数据已导出到：", DST)
print("关系：fact_sales[customer_id]->dim_customer；fact_sales[DateKey]->dim_date；")
print("      fact_items[product_id]->dim_product；fact_items[seller_id]->dim_seller；")
print("      fact_items[DateKey]->dim_date；dim_customer[state]->dim_state_geo[state]。")
