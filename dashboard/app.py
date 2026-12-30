# -*- coding: utf-8 -*-
"""
Olist 巴西电商分析看板（Streamlit + Plotly）
================================================
数据来源：analysis/powerbi/data 下的 Power BI 星型模型 CSV（由 09_powerbi_export.py 导出）。
直接读取 CSV，无需启动 MySQL。

启动：
    D:\\data-analysis-projects\\.venv\\Scripts\\python.exe -m streamlit run app.py
或双击同目录「启动看板.bat」。

口径提醒：
- GMV / AOV / 复购 / 配送 / 评价默认只统计 status = delivered 的有效订单（可在左侧改）。
- 商品品类图基于商品行表 fact_order_items，金额字段是 item_gmv，不能与订单支付额重复相加。
- RFM 页是全量已交付客户快照，不随左侧日期筛选变化。
"""

from __future__ import annotations

import os
import shutil
import tempfile
import zipfile
from pathlib import Path
from urllib.request import urlopen

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# ----------------------------------------------------------------------------
# 路径与全局配置
# ----------------------------------------------------------------------------
APP_DIR = Path(__file__).resolve().parent
DEFAULT_DATA_DIR = APP_DIR.parent / "analysis" / "powerbi" / "data"

# 云端部署时仓库不含 CSV（.gitignore 精简策略），首次启动从 GitHub Release 数据包下载。
# 本地若已由 09_powerbi_export.py 生成 CSV，则优先读本地，不会触发下载。
DATA_URL = os.environ.get(
    "OLIST_DATA_URL",
    "https://github.com/whitebai-1/olist-ecommerce-analysis/releases/download/"
    "dashboard-data-v1/olist-powerbi-data.zip",
)
REQUIRED_DATA_FILES = [
    "fact_sales_orders.csv",
    "fact_order_items.csv",
    "dim_customer.csv",
    "dim_product.csv",
    "dim_seller.csv",
    "dim_state_geo.csv",
]


def _has_required_csv(d: Path) -> bool:
    return d.is_dir() and all((d / name).exists() for name in REQUIRED_DATA_FILES)


def _locate_csv_dir(d: Path) -> Path | None:
    """定位事实表所在目录，兼容压缩包内多嵌套一层文件夹的情况。"""
    if _has_required_csv(d):
        return d
    hits = list(d.rglob("fact_sales_orders.csv")) if d.exists() else []
    return hits[0].parent if hits else None


def _download_data_bundle(url: str, target: Path) -> Path:
    target.mkdir(parents=True, exist_ok=True)
    zip_path = target.parent / f"{target.name}_download.zip"
    with urlopen(url, timeout=180) as resp, open(zip_path, "wb") as f:
        shutil.copyfileobj(resp, f)
    with zipfile.ZipFile(zip_path) as zf:
        target_resolved = target.resolve()
        for member in zf.namelist():  # 防 zip-slip 路径穿越
            dest = (target / member).resolve()
            if not str(dest).startswith(str(target_resolved)):
                raise RuntimeError(f"数据包中存在非法路径：{member}")
        zf.extractall(target)
    zip_path.unlink(missing_ok=True)
    located = _locate_csv_dir(target)
    if located is None:
        raise FileNotFoundError("数据包解压后未找到 fact_sales_orders.csv")
    return located


def resolve_data_dir() -> Path:
    """数据目录优先级：显式环境变量 → 仓库内置 CSV → 云端缓存（缺失则下载）。"""
    env_dir = Path(os.environ["OLIST_PBI_DATA"]) if os.environ.get("OLIST_PBI_DATA") else None

    if env_dir is not None:
        located = _locate_csv_dir(env_dir)
        if located is not None:
            return located

    located = _locate_csv_dir(DEFAULT_DATA_DIR)
    if located is not None:
        return located

    cache_dir = Path(tempfile.gettempdir()) / "olist_dashboard_data"
    located = _locate_csv_dir(cache_dir)
    if located is not None:
        return located

    return _download_data_bundle(DATA_URL, env_dir if env_dir is not None else cache_dir)

# 巴西各州中文译名（仅用于图表可读化；缺失时回退原缩写）
STATE_CN = {
    "AC": "阿克里", "AL": "阿拉戈斯", "AM": "亚马孙", "AP": "阿马帕", "BA": "巴伊亚",
    "CE": "塞阿拉", "DF": "联邦区", "ES": "圣埃斯皮里图", "GO": "戈亚斯", "MA": "马拉尼昂",
    "MG": "米纳斯吉拉斯", "MS": "南马托格罗索", "MT": "马托格罗索", "PA": "帕拉",
    "PB": "帕拉伊巴", "PE": "伯南布哥", "PI": "皮奥伊", "PR": "巴拉那", "RJ": "里约热内卢",
    "RN": "北里奥格兰德", "RO": "朗多尼亚", "RR": "罗赖马", "RS": "南里奥格兰德",
    "SC": "圣卡塔琳娜", "SE": "塞尔希培", "SP": "圣保罗", "TO": "托坎廷斯",
}

RFM_ORDER = [
    "重要价值客户", "重要保持客户", "重要发展客户", "重要挽留客户",
    "一般价值客户", "一般保持客户", "一般发展客户", "一般挽留客户",
]

COLOR_SEQ = ["#2E86AB", "#A23B72", "#F18F01", "#C73E1D", "#3B8132",
             "#6A4C93", "#1B998B", "#E07A5F", "#577590", "#BC4749"]

st.set_page_config(
    page_title="Olist 电商分析看板",
    page_icon="🛒",
    layout="wide",
    initial_sidebar_state="expanded",
)

# 让 Plotly 图表中文字体更稳
PLOT_FONT = dict(family="Microsoft YaHei, SimHei, Arial, sans-serif", size=13)


# ----------------------------------------------------------------------------
# 数据加载（缓存）
# ----------------------------------------------------------------------------
@st.cache_data(show_spinner="正在加载星型模型数据，首次约需几秒……")
def load_data(data_dir: str):
    d = Path(data_dir)
    if not d.exists():
        raise FileNotFoundError(f"数据目录不存在：{d}")

    orders = pd.read_csv(d / "fact_sales_orders.csv", parse_dates=["purchase_date"])
    items = pd.read_csv(d / "fact_order_items.csv")
    customers = pd.read_csv(d / "dim_customer.csv")
    products = pd.read_csv(d / "dim_product.csv")
    sellers = pd.read_csv(d / "dim_seller.csv")
    state_geo = pd.read_csv(d / "dim_state_geo.csv")

    rfm_path = d / "rfm_customers.csv"
    rfm = pd.read_csv(rfm_path) if rfm_path.exists() else pd.DataFrame()

    # 客户州/城市挂到订单与商品行（一个 customer_id 对应一行客户维度）
    cust_dim = customers[["customer_id", "customer_unique_id", "city", "state", "lat", "lng"]]
    orders = orders.merge(
        cust_dim[["customer_id", "city", "state"]], on="customer_id", how="left"
    )
    items = items.merge(
        cust_dim[["customer_id", "state"]], on="customer_id", how="left"
    )
    items["purchase_date"] = pd.to_datetime(items["DateKey"].astype(str), format="%Y%m%d", errors="coerce")

    orders["YearMonth"] = orders["purchase_date"].dt.to_period("M").astype(str)
    items["YearMonth"] = items["purchase_date"].dt.to_period("M").astype(str)
    orders["state_cn"] = orders["state"].map(STATE_CN).fillna(orders["state"])
    items["state_cn"] = items["state"].map(STATE_CN).fillna(items["state"])
    state_geo["state_cn"] = state_geo["state"].map(STATE_CN).fillna(state_geo["state"])

    return {
        "orders": orders,
        "items": items,
        "customers": customers,
        "products": products,
        "sellers": sellers,
        "state_geo": state_geo,
        "rfm": rfm,
    }


try:
    with st.spinner("正在准备看板数据；云端首次启动需下载约 23MB 数据包，请稍候……"):
        DATA_DIR = resolve_data_dir()
    DATA = load_data(str(DATA_DIR))
except Exception as exc:  # noqa: BLE001
    st.error(f"数据加载失败：{exc}")
    st.info(
        "本地运行请先执行 `python analysis/09_powerbi_export.py` 生成 "
        "`analysis/powerbi/data/`；云端部署会自动从 GitHub Release 下载数据包。"
        "也可用环境变量 OLIST_PBI_DATA 指定数据目录、OLIST_DATA_URL 覆盖下载地址。"
    )
    st.stop()

ORDERS = DATA["orders"]
ITEMS = DATA["items"]
STATE_GEO = DATA["state_geo"]
RFM = DATA["rfm"]


# ----------------------------------------------------------------------------
# 侧边栏全局筛选
# ----------------------------------------------------------------------------
st.sidebar.title("🛒 Olist 看板")
st.sidebar.caption("巴西电商 9.9 万订单 · 2016-09 至 2018-10")

min_date = ORDERS["purchase_date"].min().date()
max_date = ORDERS["purchase_date"].max().date()
date_range = st.sidebar.date_input(
    "购买日期范围",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date,
)
if isinstance(date_range, tuple) and len(date_range) == 2:
    start_date, end_date = date_range
else:
    start_date, end_date = min_date, max_date

all_status = sorted(ORDERS["status"].dropna().unique().tolist())
default_status = ["delivered"] if "delivered" in all_status else all_status
status_sel = st.sidebar.multiselect("订单状态", all_status, default=default_status)

all_states = sorted(ORDERS["state"].dropna().unique().tolist())
state_sel = st.sidebar.multiselect(
    "客户州（留空 = 全部）", all_states, default=[],
    format_func=lambda s: f"{s} · {STATE_CN.get(s, s)}",
)

st.sidebar.markdown("---")
page = st.sidebar.radio(
    "分析页面",
    ["📈 经营总览", "🛍️ 品类与商品", "🗺️ 地域分布", "🚚 配送与评价", "👥 客户 RFM", "🔎 数据明细"],
)
st.sidebar.caption(f"数据目录：`{DATA_DIR}`")


def filter_orders(df: pd.DataFrame) -> pd.DataFrame:
    m = (
        (df["purchase_date"].dt.date >= start_date)
        & (df["purchase_date"].dt.date <= end_date)
        & (df["status"].isin(status_sel))
    )
    if state_sel:
        m &= df["state"].isin(state_sel)
    return df.loc[m].copy()


def filter_items(df: pd.DataFrame) -> pd.DataFrame:
    m = (
        (df["purchase_date"].dt.date >= start_date)
        & (df["purchase_date"].dt.date <= end_date)
        & (df["status"].isin(status_sel))
    )
    if state_sel:
        m &= df["state"].isin(state_sel)
    return df.loc[m].copy()


def kpi_card(col, label: str, value: str, sub: str | None = None):
    col.metric(label, value, sub)


def style_fig(fig, height=420):
    fig.update_layout(
        font=PLOT_FONT,
        height=height,
        margin=dict(l=10, r=10, t=50, b=10),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
    )
    return fig


def fmt_money(x: float) -> str:
    return f"R$ {x:,.0f}"


# 筛选后的核心数据
f_orders = filter_orders(ORDERS)
f_items = filter_items(ITEMS)

if f_orders.empty:
    st.warning("当前筛选条件下没有订单，请放宽日期 / 状态 / 州。")
    st.stop()


# ============================================================================
# 页面 1：经营总览
# ============================================================================
def page_overview():
    st.title("📈 经营总览")

    valid = f_orders[f_orders["status"] == "delivered"] if "delivered" in status_sel else f_orders
    gmv = valid["gmv"].fillna(0).sum()
    n_orders = valid["order_id"].nunique()
    aov = gmv / n_orders if n_orders else 0

    cust_orders = valid.groupby("customer_unique_id")["order_id"].nunique()
    repeat_customers = int((cust_orders >= 2).sum())
    total_customers = int(cust_orders.shape[0])
    repeat_rate = repeat_customers / total_customers if total_customers else 0

    deliv = valid.dropna(subset=["delivery_days"])
    avg_days = deliv["delivery_days"].mean() if not deliv.empty else np.nan
    reviewed = valid[valid["has_review"] == 1]
    bad_rate = reviewed["is_bad_review"].mean() if not reviewed.empty else np.nan
    avg_score = reviewed["review_score"].mean() if not reviewed.empty else np.nan

    c1, c2, c3, c4, c5, c6 = st.columns(6)
    kpi_card(c1, "GMV（支付口径）", fmt_money(gmv))
    kpi_card(c2, "有效订单数", f"{n_orders:,}")
    kpi_card(c3, "客单价 AOV", fmt_money(aov))
    kpi_card(c4, "复购率", f"{repeat_rate*100:.2f}%", f"{repeat_customers:,} 人复购")
    kpi_card(c5, "平均配送天数", f"{avg_days:.1f} 天" if pd.notna(avg_days) else "—")
    kpi_card(c6, "差评率(1-2星)", f"{bad_rate*100:.2f}%" if pd.notna(bad_rate) else "—",
             f"均分 {avg_score:.2f}" if pd.notna(avg_score) else None)

    st.caption("说明：GMV/AOV/复购/配送/评价均基于当前筛选且默认 delivered；首尾月份可能为不完整自然月。")

    # 月度趋势
    monthly = (
        valid.groupby("YearMonth")
        .agg(gmv=("gmv", "sum"), orders=("order_id", "nunique"))
        .reset_index()
        .sort_values("YearMonth")
    )
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=monthly["YearMonth"], y=monthly["gmv"], name="GMV",
        marker_color="#2E86AB", opacity=0.75,
        hovertemplate="%{x}<br>GMV: R$ %{y:,.0f}<extra></extra>",
    ))
    fig.add_trace(go.Scatter(
        x=monthly["YearMonth"], y=monthly["orders"], name="订单数",
        mode="lines+markers", yaxis="y2", line=dict(color="#C73E1D", width=3),
        hovertemplate="%{x}<br>订单: %{y:,}<extra></extra>",
    ))
    fig.update_layout(
        title="月度 GMV 与订单量趋势",
        yaxis=dict(title="GMV (R$)"),
        yaxis2=dict(title="订单数", overlaying="y", side="right", showgrid=False),
        xaxis=dict(tickangle=-45),
    )
    st.plotly_chart(style_fig(fig, 460), width="stretch")

    col1, col2 = st.columns(2)
    with col1:
        pay = (
            valid.dropna(subset=["main_payment_type"])
            .groupby("main_payment_type")
            .agg(gmv=("gmv", "sum"), orders=("order_id", "nunique"))
            .reset_index()
            .sort_values("gmv", ascending=False)
        )
        pay["支付方式"] = pay["main_payment_type"].map({
            "credit_card": "信用卡", "boleto": "Boleto 票据", "debit_card": "借记卡",
            "voucher": "优惠券/余额", "pix": "Pix",
        }).fillna(pay["main_payment_type"])
        fig_pay = px.pie(
            pay, names="支付方式", values="gmv", hole=0.45,
            color_discrete_sequence=COLOR_SEQ, title="各支付方式 GMV 占比",
        )
        st.plotly_chart(style_fig(fig_pay, 400), width="stretch")

    with col2:
        status_cnt = (
            f_orders.groupby("status")["order_id"].nunique()
            .reset_index(name="orders").sort_values("orders", ascending=True)
        )
        status_cn = {
            "delivered": "已送达", "shipped": "已发货", "canceled": "已取消",
            "unavailable": "不可用", "invoiced": "已开票", "processing": "处理中",
            "created": "已创建", "approved": "已批准",
        }
        status_cnt["状态"] = status_cnt["status"].map(status_cn).fillna(status_cnt["status"])
        fig_st = px.bar(
            status_cnt, x="orders", y="状态", orientation="h",
            color="orders", color_continuous_scale="Blues", title="订单状态分布（含全部所选状态）",
        )
        fig_st.update_layout(coloraxis_showscale=False)
        st.plotly_chart(style_fig(fig_st, 400), width="stretch")

    with st.expander("📋 查看月度汇总表"):
        show = monthly.copy()
        show["gmv"] = show["gmv"].map(lambda x: f"{x:,.2f}")
        st.dataframe(show.rename(columns={"YearMonth": "年月", "gmv": "GMV", "orders": "订单数"}),
                     width="stretch", hide_index=True)


# ============================================================================
# 页面 2：品类与商品
# ============================================================================
def page_products():
    st.title("🛍️ 品类与商品分析")
    if f_items.empty:
        st.warning("当前筛选下没有商品行数据。")
        return

    cat = (
        f_items.dropna(subset=["category_en"])
        .groupby("category_en")
        .agg(gmv=("item_gmv", "sum"), qty=("order_item_id", "count"),
             orders=("order_id", "nunique"))
        .reset_index()
    )
    cat["客单商品额"] = cat["gmv"] / cat["orders"]
    top_n = st.slider("展示 Top N 品类", 5, 30, 15)

    c1, c2 = st.columns(2)
    with c1:
        top_gmv = cat.sort_values("gmv", ascending=False).head(top_n).sort_values("gmv")
        fig = px.bar(
            top_gmv, x="gmv", y="category_en", orientation="h",
            color="gmv", color_continuous_scale="Tealgrn",
            title=f"GMV Top {top_n} 品类（商品行金额）",
            labels={"gmv": "GMV (R$)", "category_en": "品类"},
        )
        fig.update_layout(coloraxis_showscale=False)
        st.plotly_chart(style_fig(fig, 520), width="stretch")
    with c2:
        top_qty = cat.sort_values("qty", ascending=False).head(top_n).sort_values("qty")
        fig2 = px.bar(
            top_qty, x="qty", y="category_en", orientation="h",
            color="qty", color_continuous_scale="Sunsetdark",
            title=f"销量 Top {top_n} 品类（件数）",
            labels={"qty": "销量（件）", "category_en": "品类"},
        )
        fig2.update_layout(coloraxis_showscale=False)
        st.plotly_chart(style_fig(fig2, 520), width="stretch")

    st.markdown("### 运费负担")
    freight = f_items.dropna(subset=["price", "freight_value"]).copy()
    freight["freight_ratio"] = freight["freight_value"] / freight["price"].replace(0, np.nan)
    fr = freight["freight_ratio"].replace([np.inf], np.nan).dropna()
    c1, c2, c3 = st.columns(3)
    kpi_card(c1, "平均运费/商品价", f"{fr.mean()*100:.1f}%")
    kpi_card(c2, "中位数运费占比", f"{fr.median()*100:.1f}%")
    kpi_card(c3, "商品行 GMV", fmt_money(freight["item_gmv"].sum()))

    with st.expander("📋 品类明细（按 GMV 降序）"):
        show = cat.sort_values("gmv", ascending=False).copy()
        show["gmv"] = show["gmv"].round(2)
        show["客单商品额"] = show["客单商品额"].round(2)
        st.dataframe(
            show.rename(columns={
                "category_en": "品类", "gmv": "GMV", "qty": "销量",
                "orders": "订单数", "客单商品额": "单均商品额",
            }),
            width="stretch", hide_index=True,
        )


# ============================================================================
# 页面 3：地域分布
# ============================================================================
def page_geo():
    st.title("🗺️ 地域分布")
    geo_orders = f_orders.dropna(subset=["state"])
    if geo_orders.empty:
        st.warning("当前筛选下没有地域数据。")
        return

    by_state = (
        geo_orders.groupby("state")
        .agg(gmv=("gmv", "sum"), orders=("order_id", "nunique"),
             customers=("customer_unique_id", "nunique"),
             avg_days=("delivery_days", "mean"),
             bad_rate=("is_bad_review", "mean"))
        .reset_index()
        .merge(STATE_GEO[["state", "lat", "lng"]], on="state", how="left")
    )
    by_state["state_cn"] = by_state["state"].map(STATE_CN).fillna(by_state["state"])

    metric = st.radio("地图指标", ["GMV", "订单数", "客户数", "平均配送天数"], horizontal=True)
    col_map = {"GMV": "gmv", "订单数": "orders", "客户数": "customers", "平均配送天数": "avg_days"}
    value_col = col_map[metric]

    c1, c2 = st.columns([3, 2])
    with c1:
        fig_map = px.scatter_geo(
            by_state, lat="lat", lon="lng", size="gmv", color=value_col,
            hover_name="state_cn",
            hover_data={"state": True, "gmv": ":,.0f", "orders": True,
                        "customers": True, "avg_days": ":.1f", "lat": False, "lng": False},
            color_continuous_scale="Viridis",
            size_max=42, title=f"各州{metric}分布（气泡大小=GMV）",
        )
        fig_map.update_geos(
            scope="south america",
            center=dict(lat=-14, lon=-53),
            lataxis_range=[-34, 6], lonaxis_range=[-74, -34],
            showcountries=True, countrycolor="#cccccc",
            showland=True, landcolor="#f4f4f4",
        )
        st.plotly_chart(style_fig(fig_map, 560), width="stretch")

    with c2:
        top = by_state.sort_values(value_col, ascending=False).head(15).sort_values(value_col)
        fig_bar = px.bar(
            top, x=value_col, y="state_cn", orientation="h",
            color=value_col, color_continuous_scale="Blues",
            title=f"{metric} Top 15 州",
        )
        fig_bar.update_layout(coloraxis_showscale=False)
        st.plotly_chart(style_fig(fig_bar, 560), width="stretch")

    with st.expander("📋 州级明细表"):
        show = by_state.sort_values("gmv", ascending=False).copy()
        for c in ["gmv", "avg_days", "bad_rate"]:
            show[c] = show[c].round(3)
        st.dataframe(
            show[["state", "state_cn", "gmv", "orders", "customers", "avg_days", "bad_rate"]]
            .rename(columns={
                "state": "缩写", "state_cn": "州", "gmv": "GMV", "orders": "订单数",
                "customers": "客户数", "avg_days": "平均配送天数", "bad_rate": "差评率",
            }),
            width="stretch", hide_index=True,
        )


# ============================================================================
# 页面 4：配送与评价
# ============================================================================
def page_delivery():
    st.title("🚚 配送时长与评价关系")
    d = f_orders[(f_orders["status"] == "delivered") & (f_orders["has_review"] == 1)].copy()
    d = d.dropna(subset=["delivery_days", "review_score"])
    if d.empty:
        st.warning("当前筛选下没有带评价的已送达订单。")
        return

    bins = [-np.inf, 3, 7, 14, 21, 30, np.inf]
    labels = ["0-3天", "4-7天", "8-14天", "15-21天", "22-30天", "30天以上"]
    d["配送区间"] = pd.cut(d["delivery_days"], bins=bins, labels=labels)

    grp = (
        d.groupby("配送区间", observed=False)
        .agg(orders=("order_id", "nunique"),
             bad_rate=("is_bad_review", "mean"),
             avg_score=("review_score", "mean"))
        .reset_index()
    )

    late = d[d["delay_days"] > 0]
    ontime = d[d["delay_days"] <= 0]
    c1, c2, c3, c4 = st.columns(4)
    kpi_card(c1, "样本订单", f"{len(d):,}")
    kpi_card(c2, "整体差评率", f"{d['is_bad_review'].mean()*100:.2f}%")
    kpi_card(c3, "延迟订单差评率",
             f"{late['is_bad_review'].mean()*100:.2f}%" if len(late) else "—",
             f"均分 {late['review_score'].mean():.2f}" if len(late) else None)
    kpi_card(c4, "准时/提前差评率",
             f"{ontime['is_bad_review'].mean()*100:.2f}%" if len(ontime) else "—",
             f"均分 {ontime['review_score'].mean():.2f}" if len(ontime) else None)

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=grp["配送区间"].astype(str), y=(grp["bad_rate"] * 100),
        name="差评率(%)", marker_color="#C73E1D", opacity=0.8,
        text=[f"{v*100:.1f}%" if pd.notna(v) else "" for v in grp["bad_rate"]],
        textposition="outside",
        hovertemplate="%{x}<br>差评率: %{y:.2f}%<extra></extra>",
    ))
    fig.add_trace(go.Scatter(
        x=grp["配送区间"].astype(str), y=grp["avg_score"],
        name="平均评分", mode="lines+markers", yaxis="y2",
        line=dict(color="#2E86AB", width=3),
        hovertemplate="%{x}<br>均分: %{y:.2f}<extra></extra>",
    ))
    fig.update_layout(
        title="配送时长越长，差评率越高（柱=差评率，线=平均评分）",
        yaxis=dict(title="差评率 (%)"),
        yaxis2=dict(title="平均评分", range=[1, 5], overlaying="y", side="right", showgrid=False),
    )
    st.plotly_chart(style_fig(fig, 460), width="stretch")

    col1, col2 = st.columns(2)
    with col1:
        score_cnt = d["review_score"].value_counts().sort_index().reset_index()
        score_cnt.columns = ["评分", "订单数"]
        score_cnt["评分"] = score_cnt["评分"].astype(int).astype(str) + "星"
        fig_s = px.bar(
            score_cnt, x="评分", y="订单数", color="订单数",
            color_continuous_scale="RdYlGn", title="评价分数分布",
        )
        fig_s.update_layout(coloraxis_showscale=False)
        st.plotly_chart(style_fig(fig_s, 380), width="stretch")
    with col2:
        corr = d[["delivery_days", "delay_days", "review_score"]].corr()
        fig_c = px.imshow(
            corr, text_auto=".2f", color_continuous_scale="RdBu_r", zmin=-1, zmax=1,
            title="配送天数 / 延迟 / 评分 相关性",
        )
        st.plotly_chart(style_fig(fig_c, 380), width="stretch")

    with st.expander("📋 配送分箱明细"):
        show = grp.copy()
        show["bad_rate"] = (show["bad_rate"] * 100).round(2)
        show["avg_score"] = show["avg_score"].round(2)
        st.dataframe(
            show.rename(columns={"配送区间": "配送区间", "orders": "订单数",
                                 "bad_rate": "差评率%", "avg_score": "平均评分"}),
            width="stretch", hide_index=True,
        )


# ============================================================================
# 页面 5：客户 RFM
# ============================================================================
def page_rfm():
    st.title("👥 客户 RFM 分层")
    if RFM.empty:
        st.warning("未找到 rfm_customers.csv。")
        return
    st.caption("RFM 为全量已交付客户快照（快照日=最大购买日+1），不随左侧日期筛选变化。")

    seg = (
        RFM.groupby("rfm_segment")
        .agg(customers=("customer_unique_id", "nunique"),
             gmv=("monetary", "sum"),
             avg_recency=("recency_days", "mean"),
             avg_freq=("frequency", "mean"))
        .reset_index()
    )
    seg["人数占比"] = seg["customers"] / seg["customers"].sum()
    seg["GMV占比"] = seg["gmv"] / seg["gmv"].sum()
    # 按预设顺序排序，未覆盖的分层追加在后面
    seg["ord"] = seg["rfm_segment"].map({k: i for i, k in enumerate(RFM_ORDER)})
    seg = seg.sort_values(["ord", "customers"], na_position="last")

    total_c = seg["customers"].sum()
    total_g = seg["gmv"].sum()
    c1, c2, c3 = st.columns(3)
    kpi_card(c1, "RFM 客户数", f"{total_c:,}")
    kpi_card(c2, "RFM 累计 GMV", fmt_money(total_g))
    retain = seg[seg["rfm_segment"].str.contains("挽留", na=False)]
    kpi_card(c3, "挽留类客户占比",
             f"{retain['customers'].sum()/total_c*100:.1f}%",
             f"贡献 GMV {retain['gmv'].sum()/total_g*100:.1f}%")

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=seg["rfm_segment"], y=seg["人数占比"] * 100,
        name="人数占比(%)", marker_color="#2E86AB",
        text=[f"{v*100:.1f}%" for v in seg["人数占比"]], textposition="outside",
    ))
    fig.add_trace(go.Bar(
        x=seg["rfm_segment"], y=seg["GMV占比"] * 100,
        name="GMV占比(%)", marker_color="#F18F01",
        text=[f"{v*100:.1f}%" for v in seg["GMV占比"]], textposition="outside",
    ))
    fig.update_layout(barmode="group", title="各 RFM 分层：人数占比 vs GMV 占比",
                      xaxis_tickangle=-30, yaxis_title="占比 (%)")
    st.plotly_chart(style_fig(fig, 460), width="stretch")

    col1, col2 = st.columns(2)
    with col1:
        fig_r = px.histogram(RFM, x="recency_days", nbins=40,
                             title="R：最近购买间隔分布（天）", color_discrete_sequence=["#3B8132"])
        st.plotly_chart(style_fig(fig_r, 360), width="stretch")
    with col2:
        freq = RFM["frequency"].clip(upper=6).value_counts().sort_index()
        fig_f = px.bar(x=freq.index.astype(str), y=freq.values,
                       labels={"x": "购买频次（6=6次及以上）", "y": "客户数"},
                       title="F：购买频次分布", color_discrete_sequence=["#6A4C93"])
        st.plotly_chart(style_fig(fig_f, 360), width="stretch")

    with st.expander("📋 RFM 分层汇总与客户明细"):
        show = seg.drop(columns=["ord"]).copy()
        show["gmv"] = show["gmv"].round(2)
        show["人数占比"] = (show["人数占比"] * 100).round(2)
        show["GMV占比"] = (show["GMV占比"] * 100).round(2)
        st.dataframe(
            show.rename(columns={
                "rfm_segment": "分层", "customers": "客户数", "gmv": "GMV",
                "avg_recency": "平均最近间隔", "avg_freq": "平均频次",
            }),
            width="stretch", hide_index=True,
        )
        st.markdown("**客户级明细（前 1000 行）**")
        st.dataframe(RFM.head(1000), width="stretch", hide_index=True)


# ============================================================================
# 页面 6：数据明细
# ============================================================================
def page_detail():
    st.title("🔎 数据明细")
    tab1, tab2, tab3 = st.tabs(["订单事实", "商品行事实", "RFM 客户"])
    with tab1:
        cols = ["order_id", "customer_unique_id", "state", "purchase_date", "status",
                "gmv", "main_payment_type", "delivery_days", "delay_days",
                "review_score", "is_bad_review"]
        cols = [c for c in cols if c in f_orders.columns]
        st.dataframe(f_orders[cols].head(2000), width="stretch", hide_index=True)
        st.caption(f"仅预览前 2000 行；当前筛选共 {len(f_orders):,} 行。")
    with tab2:
        cols = ["order_id", "category_en", "state", "status", "price",
                "freight_value", "item_gmv", "purchase_date"]
        cols = [c for c in cols if c in f_items.columns]
        st.dataframe(f_items[cols].head(2000), width="stretch", hide_index=True)
        st.caption(f"仅预览前 2000 行；当前筛选共 {len(f_items):,} 行。")
    with tab3:
        if not RFM.empty:
            st.dataframe(RFM.head(2000), width="stretch", hide_index=True)


# ----------------------------------------------------------------------------
# 路由
# ----------------------------------------------------------------------------
if page.startswith("📈"):
    page_overview()
elif page.startswith("🛍️"):
    page_products()
elif page.startswith("🗺️"):
    page_geo()
elif page.startswith("🚚"):
    page_delivery()
elif page.startswith("👥"):
    page_rfm()
else:
    page_detail()
