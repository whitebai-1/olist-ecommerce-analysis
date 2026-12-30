# Olist 电商分析看板（Streamlit）

基于 Power BI 星型模型 CSV 的纯 Python 交互看板，**无需启动 MySQL**。

> 🌐 **在线体验（免安装）**：<https://whitebai-1-olist-ecommerce-analysis-dashboardapp-cncpmw.streamlit.app/>
>
> 免费实例空闲后会休眠，首次打开约需 30–60 秒唤醒；云端没有提交 CSV，应用会在首次启动时自动从 GitHub Release（tag `dashboard-data-v1`）下载约 23MB 数据包并解压，无需手动操作。

## 一、启动方式

### 方式 1：双击启动（推荐）

双击本目录下的 **`启动看板.bat`**，等待浏览器自动打开 <http://localhost:8501>。
关闭黑色命令行窗口即停止服务。

### 方式 2：命令行启动

```powershell
cd D:\data-analysis-projects\olist\dashboard
D:\data-analysis-projects\.venv\Scripts\python.exe -m streamlit run app.py
```

若 8501 端口被占用：

```powershell
D:\data-analysis-projects\.venv\Scripts\python.exe -m streamlit run app.py --server.port 8502
```

## 二、数据来源

默认读取：

```
D:\data-analysis-projects\olist\analysis\powerbi\data\
```

| 文件 | 粒度 | 用途 |
|---|---|---|
| `fact_sales_orders.csv` | 订单 | GMV、AOV、配送、评价、支付、复购 |
| `fact_order_items.csv` | 商品行 | 品类销量/金额、运费 |
| `dim_customer.csv` | 客户 | 客户州/城市 |
| `dim_product.csv` | 商品 | 品类属性 |
| `dim_seller.csv` | 卖家 | 卖家地域 |
| `dim_state_geo.csv` | 州 | 地图经纬度 |
| `dim_date.csv` | 日期 | 日期维度 |
| `rfm_customers.csv` | 客户 | RFM 分层 |

若数据目录被移动，可用环境变量指定：

```powershell
$env:OLIST_PBI_DATA = "你的\data\目录"
D:\data-analysis-projects\.venv\Scripts\python.exe -m streamlit run app.py
```

重新生成这些 CSV：在 `analysis` 目录运行 `09_powerbi_export.py`（需先按手册完成清洗与入库）。

## 三、页面说明

1. **经营总览**：GMV、订单数、AOV、复购率、平均配送天数、差评率；月度趋势、支付方式、订单状态。
2. **品类与商品**：GMV/销量 Top N 品类、运费占比、品类明细。
3. **地域分布**：各州 GMV/订单/客户/配送天数地图气泡与排名。
4. **配送与评价**：配送时长分箱差评率+评分双轴、延迟对比、评分分布、相关性。
5. **客户 RFM**：八层人数与 GMV 占比、R/F 分布、客户明细。
6. **数据明细**：订单、商品行、RFM 预览。

左侧可按**日期范围、订单状态、客户州**全局筛选（RFM 为全量快照，不随筛选变化）。

## 四、口径注意

- GMV/AOV/复购/配送/评价默认只统计 `delivered` 有效订单，可在左侧改状态。
- 品类金额来自商品行 `item_gmv`，**不能**与订单支付额 `gmv` 直接相加，避免一对多重复计算。
- 复购按 `customer_unique_id` 计算；RFM 快照日为最大购买日 + 1。
- 数据覆盖 2016-09 至 2018-10，首尾为不完整自然月。

## 五、常见问题

- **页面提示数据目录不存在**：确认 `analysis\powerbi\data` 下有 8 个 CSV，或设置 `OLIST_PBI_DATA`。
- **图表中文乱码**：代码已指定微软雅黑；若系统无该字体，安装中文字体后重启。
- **端口无法访问**：检查命令行窗口是否报错、8501 是否被其他程序占用，换端口重试。
