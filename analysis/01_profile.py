# -*- coding: utf-8 -*-
"""
Olist 数据质量探查（只读原始 CSV，不修改源文件）。
输出：
  analysis/output/01_profile_report.txt
  analysis/output/01_profile.json
运行：
  D:\\data-analysis-projects\\.venv\\Scripts\\python.exe analysis\\01_profile.py
"""
import sys, json
from pathlib import Path
import pandas as pd

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

BASE = Path(r"D:\data-analysis-projects\olist")
OUT = BASE / "analysis" / "output"
OUT.mkdir(parents=True, exist_ok=True)

FILES = {
    "customers": "olist_customers_dataset.csv",
    "geolocation": "olist_geolocation_dataset.csv",
    "order_items": "olist_order_items_dataset.csv",
    "payments": "olist_order_payments_dataset.csv",
    "reviews": "olist_order_reviews_dataset.csv",
    "orders": "olist_orders_dataset.csv",
    "products": "olist_products_dataset.csv",
    "sellers": "olist_sellers_dataset.csv",
    "category_translation": "product_category_name_translation.csv",
}

lines = []
def log(*args):
    s = " ".join(str(a) for a in args)
    print(s)
    lines.append(s)

data = {}
report = {}

for name, fn in FILES.items():
    fp = BASE / fn
    df = pd.read_csv(fp, low_memory=False)
    data[name] = df
    miss = {k: int(v) for k, v in df.isna().sum().items() if v > 0}
    log("\n" + "=" * 70)
    log(f"[{name}] {fn}  rows={len(df):,}  cols={df.shape[1]}")
    log("columns:", list(df.columns))
    log("missing:", miss if miss else "none")
    log("duplicated_full_rows:", int(df.duplicated().sum()))
    report[name] = {
        "file": fn, "rows": int(len(df)), "cols": int(df.shape[1]),
        "columns": list(df.columns), "missing": miss,
        "dup_full_rows": int(df.duplicated().sum()),
    }

def uniq(table, col):
    df = data[table]
    return {"rows": int(len(df)), "distinct": int(df[col].nunique(dropna=False)),
            "nulls": int(df[col].isna().sum()),
            "dup_keys": int(len(df) - df[col].nunique(dropna=False))}

log("\n" + "#" * 70)
log("# 主键/唯一键核查")
pk_checks = {
    "customers.customer_id": uniq("customers", "customer_id"),
    "customers.customer_unique_id": uniq("customers", "customer_unique_id"),
    "orders.order_id": uniq("orders", "order_id"),
    "products.product_id": uniq("products", "product_id"),
    "sellers.seller_id": uniq("sellers", "seller_id"),
    "reviews.review_id": uniq("reviews", "review_id"),
    "reviews.order_id": uniq("reviews", "order_id"),
    "payments.(order_id,payment_sequential)": {
        "rows": int(len(data["payments"])),
        "distinct": int(data["payments"][["order_id", "payment_sequential"]].drop_duplicates().shape[0]),
        "dup_keys": int(len(data["payments"]) - data["payments"][["order_id", "payment_sequential"]].drop_duplicates().shape[0])},
    "items.(order_id,order_item_id)": {
        "rows": int(len(data["order_items"])),
        "distinct": int(data["order_items"][["order_id", "order_item_id"]].drop_duplicates().shape[0]),
        "dup_keys": int(len(data["order_items"]) - data["order_items"][["order_id", "order_item_id"]].drop_duplicates().shape[0])},
    "translation.product_category_name": uniq("category_translation", "product_category_name"),
    "geolocation.geolocation_zip_code_prefix": uniq("geolocation", "geolocation_zip_code_prefix"),
}
for k, v in pk_checks.items():
    log(f"  {k}: {v}")
report["keys"] = pk_checks

log("\n" + "#" * 70)
log("# 订单状态分布")
status = data["orders"]["order_status"].value_counts(dropna=False)
log(status.to_string())
report["order_status"] = {str(k): int(v) for k, v in status.items()}

log("\n# 评价分数分布")
rs = data["reviews"]["review_score"].value_counts(dropna=False).sort_index()
log(rs.to_string())
report["review_score"] = {str(k): int(v) for k, v in rs.items()}

log("\n# 支付方式分布")
pt = data["payments"]["payment_type"].value_counts(dropna=False)
log(pt.to_string())
report["payment_type"] = {str(k): int(v) for k, v in pt.items()}

log("\n# 时间范围（order_purchase_timestamp）")
ts = pd.to_datetime(data["orders"]["order_purchase_timestamp"], errors="coerce")
log("min:", ts.min(), " max:", ts.max(), " parse_null:", int(ts.isna().sum()))
report["purchase_range"] = {"min": str(ts.min()), "max": str(ts.max()), "parse_null": int(ts.isna().sum())}

delivered = data["orders"][data["orders"]["order_status"] == "delivered"].copy()
for c in ["order_purchase_timestamp", "order_delivered_customer_date", "order_estimated_delivery_date"]:
    delivered[c] = pd.to_datetime(delivered[c], errors="coerce")
dd = (delivered["order_delivered_customer_date"] - delivered["order_purchase_timestamp"]).dt.total_seconds() / 86400
log("已送达订单配送天数: n=%d mean=%.2f median=%.2f p90=%.2f max=%.2f 缺失送达时间=%d"
    % (len(dd), dd.mean(), dd.median(), dd.quantile(.9), dd.max(), int(delivered["order_delivered_customer_date"].isna().sum())))
report["delivery_days"] = {"n": int(len(dd)), "mean": round(float(dd.mean()), 2),
                           "median": round(float(dd.median()), 2), "p90": round(float(dd.quantile(.9)), 2),
                           "max": round(float(dd.max()), 2)}

log("\n" + "#" * 70)
log("# 外键孤儿检查（子表键不在父表中的数量）")
def orphans(child, ccol, parent, pcol):
    pset = set(data[parent][pcol].dropna())
    c = data[child][ccol]
    n = int((~c.isin(pset) & c.notna()).sum())
    log(f"  {child}.{ccol} -> {parent}.{pcol}: orphan={n:,}")
    return n

fk = {
    "orders.customer_id->customers": orphans("orders", "customer_id", "customers", "customer_id"),
    "items.order_id->orders": orphans("order_items", "order_id", "orders", "order_id"),
    "items.product_id->products": orphans("order_items", "product_id", "products", "product_id"),
    "items.seller_id->sellers": orphans("order_items", "seller_id", "sellers", "seller_id"),
    "payments.order_id->orders": orphans("payments", "order_id", "orders", "order_id"),
    "reviews.order_id->orders": orphans("reviews", "order_id", "orders", "order_id"),
}
# 品类：products 中非空 category 未被翻译表覆盖
trans = set(data["category_translation"]["product_category_name"].dropna())
prod_cat = data["products"]["product_category_name"]
miss_cat = int(prod_cat.isna().sum())
untrans = int((prod_cat.notna() & ~prod_cat.isin(trans)).sum())
log(f"  products.category 为空={miss_cat:,}; 非空但无英文翻译={untrans:,}")
fk["products.category_null"] = miss_cat
fk["products.category_untranslated"] = untrans
# zip 覆盖率
geo_zips = set(data["geolocation"]["geolocation_zip_code_prefix"].dropna())
c_zip = data["customers"]["customer_zip_code_prefix"]
s_zip = data["sellers"]["seller_zip_code_prefix"]
log(f"  customers zip 不在 geolocation: {int((~c_zip.isin(geo_zips)).sum()):,} / {len(c_zip):,}")
log(f"  sellers   zip 不在 geolocation: {int((~s_zip.isin(geo_zips)).sum()):,} / {len(s_zip):,}")
fk["customers_zip_missing_geo"] = int((~c_zip.isin(geo_zips)).sum())
fk["sellers_zip_missing_geo"] = int((~s_zip.isin(geo_zips)).sum())
report["fk"] = fk

log("\n# 金额异常（<=0 或缺失）")
for tbl, cols in [("order_items", ["price", "freight_value"]), ("payments", ["payment_value"])]:
    for c in cols:
        v = pd.to_numeric(data[tbl][c], errors="coerce")
        log(f"  {tbl}.{c}: <=0 数量={int((v <= 0).sum()):,}, 缺失/非数值={int(v.isna().sum()):,}, 合计={v.sum():,.2f}")

# 口径对比：items 金额 vs payments 金额（仅 delivered）
o = data["orders"][["order_id", "order_status"]]
it = data["order_items"].merge(o, on="order_id")
pay = data["payments"].merge(o, on="order_id")
it_del = it[it.order_status == "delivered"]
pay_del = pay[pay.order_status == "delivered"]
items_gmv = (it_del["price"] + it_del["freight_value"]).sum()
pay_gmv = pay_del["payment_value"].sum()
log(f"\n# GMV 口径对比（delivered）")
log(f"  order_items(price+freight) = {items_gmv:,.2f}")
log(f"  payments.payment_value     = {pay_gmv:,.2f}")
log(f"  差异 = {pay_gmv - items_gmv:,.2f}（分期/抹零/券等导致，建议主口径用 payments，items 用于品类/卖家拆解）")
report["gmv"] = {"items": round(float(items_gmv), 2), "payments": round(float(pay_gmv), 2)}

(OUT / "01_profile_report.txt").write_text("\n".join(lines), encoding="utf-8")
(OUT / "01_profile.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
log("\nSAVED:", OUT / "01_profile_report.txt")
