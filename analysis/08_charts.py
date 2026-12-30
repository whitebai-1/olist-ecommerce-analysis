# -*- coding: utf-8 -*-
"""
RFM 客户分层 + 配送时长-差评关系 可视化（直接读清洗后 CSV，口径与 05_rfm_delivery.sql 一致）。
输出：
  figures/rfm_segments.png
  figures/delivery_bad_review.png
  output/rfm_customers_python.csv
  output/08_charts_summary.txt
"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "Arial Unicode MS"]
plt.rcParams["axes.unicode_minus"] = False

BASE = Path(r"D:\data-analysis-projects\olist")
CLEAN = BASE / "analysis" / "clean"
FIG = BASE / "analysis" / "figures"
OUT = BASE / "analysis" / "output"
FIG.mkdir(parents=True, exist_ok=True)
OUT.mkdir(parents=True, exist_ok=True)

lines = []
def log(*a):
    s = " ".join(str(x) for x in a)
    print(s)
    lines.append(s)

# ---------- 读取 ----------
orders = pd.read_csv(CLEAN / "orders.csv", parse_dates=[
    "order_purchase_timestamp", "order_delivered_customer_date",
    "order_estimated_delivery_date"])
customers = pd.read_csv(CLEAN / "customers.csv", dtype=str)
payments = pd.read_csv(CLEAN / "order_payments.csv")
reviews = pd.read_csv(CLEAN / "order_reviews.csv", parse_dates=["review_answer_timestamp"])

# 订单级支付
pay = payments.groupby("order_id", as_index=False)["payment_value"].sum()
# 订单级最新评价
reviews = reviews.sort_values("review_answer_timestamp")
latest_rev = reviews.drop_duplicates("order_id", keep="last")[["order_id", "review_score"]]

df = (orders.merge(customers[["customer_id", "customer_unique_id", "customer_state"]],
                   on="customer_id", how="left")
            .merge(pay, on="order_id", how="left")
            .merge(latest_rev, on="order_id", how="left"))
d = df[df["order_status"] == "delivered"].copy()

# ---------- RFM ----------
snapshot = d["order_purchase_timestamp"].dt.normalize().max() + pd.Timedelta(days=1)
rfm = (d.groupby("customer_unique_id")
         .agg(last_date=("order_purchase_timestamp", "max"),
              frequency=("order_id", "nunique"),
              monetary=("payment_value", "sum"))
         .reset_index())
rfm["recency_days"] = (snapshot - rfm["last_date"].dt.normalize()).dt.days

# 用 rank(method=first) 模拟 MySQL NTILE(5)：按排序行均分为 5 桶（0-based）
r_bin = pd.qcut(rfm["recency_days"].rank(method="first"), 5, labels=False)
m_bin = pd.qcut(rfm["monetary"].rank(method="first"), 5, labels=False)
rfm["r_score"] = 5 - r_bin
rfm["m_score"] = m_bin + 1
rfm["f_score"] = np.select(
    [rfm["frequency"] >= 3, rfm["frequency"] == 2], [5, 4], default=1)

def segment(row):
    hr, hf, hm = row.r_score >= 4, row.frequency >= 2, row.m_score >= 4
    if hr and hf and hm: return "重要价值客户"
    if hr and not hf and hm: return "重要发展客户"
    if not hr and hf and hm: return "重要保持客户"
    if not hr and not hf and hm: return "重要挽留客户"
    if hr and hf and not hm: return "一般价值客户"
    if hr and not hf and not hm: return "一般发展客户"
    if not hr and hf and not hm: return "一般保持客户"
    return "一般挽留客户"

rfm["rfm_segment"] = rfm.apply(segment, axis=1)
rfm.to_csv(OUT / "rfm_customers_python.csv", index=False, encoding="utf-8-sig")

seg = (rfm.groupby("rfm_segment")
          .agg(customers=("customer_unique_id", "count"),
               avg_recency=("recency_days", "mean"),
               avg_freq=("frequency", "mean"),
               avg_monetary=("monetary", "mean"),
               gmv=("monetary", "sum"))
          .reset_index()
          .sort_values("gmv", ascending=False))
seg["customer_pct"] = 100 * seg["customers"] / seg["customers"].sum()
seg["gmv_pct"] = 100 * seg["gmv"] / seg["gmv"].sum()
log("== RFM 分层 ==")
log(seg.round(2).to_string(index=False))
repeat = (rfm["frequency"] >= 2).sum()
log(f"\n复购客户数={repeat}, 复购客户占比={100*repeat/len(rfm):.2f}%")
rep_gmv = rfm.loc[rfm.frequency >= 2, "monetary"].sum()
log(f"复购客户 GMV 贡献占比={100*rep_gmv/rfm['monetary'].sum():.2f}%")

# 图1：RFM 分层（人数 + GMV 占比）
fig, ax1 = plt.subplots(figsize=(11, 6))
y = np.arange(len(seg))
ax1.barh(y - 0.2, seg["customer_pct"], height=0.4, color="#4C78A8", label="客户占比%")
ax1.barh(y + 0.2, seg["gmv_pct"], height=0.4, color="#F58518", label="GMV占比%")
ax1.set_yticks(y)
ax1.set_yticklabels(seg["rfm_segment"])
ax1.invert_yaxis()
ax1.set_xlabel("占比（%）")
ax1.set_title("Olist RFM 客户分层：客户数占比 vs GMV 贡献占比")
ax1.legend(loc="lower right")
for i, (c, g) in enumerate(zip(seg["customer_pct"], seg["gmv_pct"])):
    ax1.text(c + 0.3, i - 0.2, f"{c:.1f}", va="center", fontsize=8)
    ax1.text(g + 0.3, i + 0.2, f"{g:.1f}", va="center", fontsize=8)
plt.tight_layout()
plt.savefig(FIG / "rfm_segments.png", dpi=150)
plt.close()

# ---------- 配送时长 vs 差评 ----------
dv = d.dropna(subset=["order_delivered_customer_date", "review_score"]).copy()
dv["delivery_days"] = (dv["order_delivered_customer_date"]
                       - dv["order_purchase_timestamp"]).dt.total_seconds() / 86400
dv["delay_days"] = (dv["order_delivered_customer_date"].dt.normalize()
                    - dv["order_estimated_delivery_date"].dt.normalize()).dt.days
dv["is_bad"] = (dv["review_score"] <= 2).astype(int)
bins = [-np.inf, 3, 7, 14, 21, 30, np.inf]
labels = ["0-3天", "4-7天", "8-14天", "15-21天", "22-30天", "30天以上"]
dv["bin"] = pd.cut(dv["delivery_days"], bins=bins, labels=labels)
b = (dv.groupby("bin", observed=False)
       .agg(orders=("order_id", "count"),
            avg_days=("delivery_days", "mean"),
            avg_score=("review_score", "mean"),
            bad_rate=("is_bad", "mean"))
       .reset_index())
b["bad_rate_pct"] = 100 * b["bad_rate"]
log("\n== 配送时长分箱 vs 差评率(评分<=2) ==")
log(b.round(3).to_string(index=False))

late = dv.groupby(dv["delay_days"] > 0).agg(
    orders=("order_id", "count"), avg_score=("review_score", "mean"),
    bad_rate=("is_bad", "mean")).reset_index()
late.columns = ["is_late", "orders", "avg_score", "bad_rate"]
late["bad_rate_pct"] = 100 * late["bad_rate"]
log("\n== 是否晚于预计送达 ==")
log(late.round(3).to_string(index=False))
corr = dv[["delivery_days", "review_score"]].corr().iloc[0, 1]
log(f"\n配送天数与评分 Pearson 相关系数 = {corr:.3f}（负相关：配送越慢评分倾向越低）")

# 图2：双轴 差评率柱 + 平均评分线
fig, ax1 = plt.subplots(figsize=(10, 6))
x = np.arange(len(b))
bars = ax1.bar(x, b["bad_rate_pct"], color="#E45756", alpha=0.8, label="差评率%(<=2星)")
ax1.set_ylabel("差评率（%）", color="#E45756")
ax1.set_xticks(x)
ax1.set_xticklabels(b["bin"])
ax1.set_xlabel("配送时长")
for i, v in enumerate(b["bad_rate_pct"]):
    ax1.text(i, v + 0.4, f"{v:.1f}%", ha="center", fontsize=9, color="#A33")
ax2 = ax1.twinx()
ax2.plot(x, b["avg_score"], color="#4C78A8", marker="o", linewidth=2, label="平均评分")
ax2.set_ylabel("平均评分（1-5）", color="#4C78A8")
ax2.set_ylim(1, 5)
for i, v in enumerate(b["avg_score"]):
    ax2.text(i, v + 0.08, f"{v:.2f}", ha="center", fontsize=9, color="#2A5")
plt.title("配送时长越长，差评率越高、平均评分越低")
fig.tight_layout()
plt.savefig(FIG / "delivery_bad_review.png", dpi=150)
plt.close()

(OUT / "08_charts_summary.txt").write_text("\n".join(lines), encoding="utf-8")
log("\n图已保存到 analysis/figures/：rfm_segments.png, delivery_bad_review.png")
