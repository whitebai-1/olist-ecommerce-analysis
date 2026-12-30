# Olist Power BI 模型 ER 关系图

本文档描述 Olist Power BI 模型中的业务表关系。Power BI 自动生成的本地日期表和日期模板属于系统日期智能对象，已从业务 ER 图中排除。

## 业务 ER 图

```mermaid
erDiagram
    dim_customer {
        string customer_id PK
        string customer_unique_id
        string city
        string state FK
        string zip
        decimal lat
        decimal lng
    }

    dim_date {
        int DateKey PK
        date Date
        int Year
        string Quarter
        int Month
        string MonthName
        string YearMonth
        int YearMonthSort
        string Weekday
    }

    dim_product {
        string product_id PK
        string category_en
        string category_pt
        decimal weight_g
    }

    dim_state_geo {
        string state PK
        decimal lat
        decimal lng
    }

    dim_seller {
        string seller_id PK
        string zip
        string city
        string state FK
    }

    fact_order_items {
        string order_id FK
        int order_item_id PK
        string product_id FK
        string seller_id FK
        string customer_id FK
        int DateKey FK
        string status
        decimal price
        decimal freight_value
        decimal item_gmv
        string category_en
    }

    fact_sales_orders {
        string order_id PK
        string customer_id FK
        string customer_unique_id FK
        int DateKey FK
        date purchase_date
        string status
        decimal gmv
        string main_payment_type
        decimal delivery_days
        decimal delay_days
        decimal review_score
        int is_bad_review
        int has_review
    }

    rfm_customers {
        string customer_unique_id PK
        date last_date
        int frequency
        decimal monetary
        int recency_days
        int r_score
        int m_score
        int f_score
        string rfm_segment
    }

    dim_state_geo ||--o{ dim_customer : "state"
    dim_state_geo ||--o{ dim_seller : "state"
    rfm_customers ||--o{ dim_customer : "customer_unique_id"
    dim_customer ||--o{ fact_order_items : "customer_id"
    dim_customer ||--|| fact_sales_orders : "customer_id（双向筛选）"
    dim_product ||--o{ fact_order_items : "product_id"
    dim_seller ||--o{ fact_order_items : "seller_id（非活动）"
    dim_date ||--o{ fact_order_items : "DateKey"
    fact_sales_orders ||--o{ fact_order_items : "order_id（非活动）"
    dim_date ||--o{ fact_sales_orders : "DateKey（非活动）"
    rfm_customers ||--o{ fact_sales_orders : "customer_unique_id（非活动）"
```

关系说明：

| 源表 | 源列 | 目标表 | 目标列 | 基数 | 状态/筛选 |
|---|---|---|---|---|---|
| dim_customer | state | dim_state_geo | state | 多对一 | 活动，单向 |
| dim_seller | state | dim_state_geo | state | 多对一 | 活动，单向 |
| dim_customer | customer_unique_id | rfm_customers | customer_unique_id | 多对一 | 活动，单向 |
| fact_order_items | customer_id | dim_customer | customer_id | 多对一 | 活动，单向 |
| fact_sales_orders | customer_id | dim_customer | customer_id | 一对一 | 活动，双向筛选 |
| fact_order_items | product_id | dim_product | product_id | 多对一 | 活动，单向 |
| fact_order_items | seller_id | dim_seller | seller_id | 多对一 | 非活动 |
| fact_order_items | DateKey | dim_date | DateKey | 多对一 | 活动，单向 |
| fact_order_items | order_id | fact_sales_orders | order_id | 多对一 | 非活动 |
| fact_sales_orders | DateKey | dim_date | DateKey | 多对一 | 非活动 |
| fact_sales_orders | customer_unique_id | rfm_customers | customer_unique_id | 多对一 | 非活动 |

## 自动日期表关系

以下关系由 Power BI 自动日期智能功能生成，未放入业务 ER 图：

| 源表 | 源列 | 目标表 | 目标列 | 状态 |
|---|---|---|---|---|
| dim_date | Date | LocalDateTable_cbd15bec-81aa-4037-ae00-31d85e0dc237 | Date | 活动 |
| dim_date | YearMonth | LocalDateTable_3807e220-83ac-41a7-a68d-543a9a945857 | YearMonth | 活动 |
| fact_sales_orders | purchase_date | LocalDateTable_2aa5d3de-8f0a-443f-a0b5-d4c447732c7c | Date | 活动 |
| rfm_customers | last_date | LocalDateTable_e9cb7633-899f-414f-b3f6-35b6cbbc6d3c | Date | 活动 |

## 表中文说明

| 表 | 中文说明 |
|---|---|
| dim_customer | 客户维度表。按订单 customer_id 记录客户地址及 customer_unique_id；customer_unique_id 可用于识别复购客户。 |
| dim_date | 日期维度表。以 DateKey 为键，包含年份、季度、月份、年月、周日等时间属性。 |
| DateTableTemplate_f94bbd02-2c1e-4675-9e1d-ea13cd8ef121 | Power BI 自动生成的日期表模板，用于日期智能自动日期功能，通常隐藏。 |
| LocalDateTable_cbd15bec-81aa-4037-ae00-31d85e0dc237 | Power BI 为某个日期列自动生成的本地日期表，用于日期智能，通常隐藏。 |
| LocalDateTable_3807e220-83ac-41a7-a68d-543a9a945857 | Power BI 为某个日期列自动生成的本地日期表，用于日期智能，通常隐藏。 |
| dim_product | 商品维度表。以 product_id 为键，包含英文/葡萄牙语商品类别和商品重量。 |
| dim_state_geo | 州/省地理维度表。以 state 为键，包含州/省经纬度，用于客户和卖家地理分析。 |
| dim_seller | 卖家维度表。以 seller_id 为键，包含卖家邮编、城市和州/省。 |
| fact_order_items | 订单商品行事实表。每行一个订单商品项，包含商品、卖家、客户、日期、状态、价格、运费和商品口径 GMV。 |
| fact_sales_orders | 订单级事实表。每行一个订单，包含客户、日期、状态、GMV、配送天数、延迟天数、评价和支付类型。 |
| LocalDateTable_2aa5d3de-8f0a-443f-a0b5-d4c447732c7c | Power BI 为订单购买日期自动生成的本地日期表，用于日期智能，通常隐藏。 |
| rfm_customers | 客户 RFM 分析表。以 customer_unique_id 为键，包含最近购买日期、购买频率、金额、近因天数及 RFM 分值和分段。 |
| LocalDateTable_e9cb7633-899f-414f-b3f6-35b6cbbc6d3c | Power BI 为 RFM 最近购买日期自动生成的本地日期表，用于日期智能，通常隐藏。 |
| 核心指标 | 度量值表。集中存放 Olist 核心销售、复购、配送评价、商品口径和取消指标。 |

## 度量值中文说明

| 度量值 | 中文说明 |
|---|---|
| GMV | 有效成交订单的 GMV；仅统计 status = delivered 的订单。 |
| 有效订单数 | status = delivered 的不同订单 ID 数量。 |
| AOV客单价 | 有效成交 GMV ÷ 有效订单数，即每个有效订单的平均成交金额。 |
| 客户数 | status = delivered 的不同 customer_unique_id 数量。 |
| 复购客户数 | 当前筛选上下文内，至少有两笔 delivered 订单的不同 customer_unique_id 数量。 |
| 复购率 | 复购客户数 ÷ 客户数，表示当前筛选上下文内客户的复购比例。 |
| 复购GMV | 当前筛选上下文内，至少有两笔 delivered 订单的客户所产生的 delivered GMV。 |
| 复购GMV占比 | 复购 GMV ÷ GMV，表示复购客户贡献的成交金额占比。 |
| 平均配送天数 | delivered 且 delivery_days 非空的平均配送天数。 |
| 平均评分 | delivered 且 has_review = 1 的平均 review_score。 |
| 差评率 | delivered 且有评价的差评订单数 ÷ 有评价订单数；差评判定依据 is_bad_review。 |
| 延迟订单差评率 | delivered、有评价且 delay_days > 0 的订单中，差评订单的比例。 |
| 准时订单差评率 | delivered、有评价且 delay_days <= 0 的订单中，差评订单的比例。 |
| 商品口径GMV | fact_order_items 中 delivered 状态的 item_gmv 合计；item_gmv = price + freight_value。 |
| 销售件数 | fact_order_items 中 delivered 状态的商品行数。 |
| 总订单数 | fact_sales_orders 中不同 order_id 的数量，不限制订单状态。 |
| 取消订单数 | status = canceled 的不同 order_id 数量。 |
| 取消率 | 取消订单数 ÷ 总订单数。 |