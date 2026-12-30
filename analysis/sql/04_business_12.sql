-- =====================================================================
-- Olist 12 个业务问题 SQL（MySQL 8，库 olist）
-- 依赖：先执行 01_schema.sql、03_load_mysql.py 导入数据、03_views.sql 建视图。
-- 统一口径：
--   * 有效成交 = order_status='delivered'（96,478 单）；取消/不可发货单独分析。
--   * GMV 主口径 = 支付表 payment_value（订单级 v_sales_order.pay_value）。
--   * 品类/卖家/商品拆解 = 明细金额 price+freight（v_order_item_base.item_gmv），
--     不能与支付表直接 JOIN 后求和（一对多会翻倍）。
--   * 复购/客户数一律使用 customer_unique_id（customer_id 每单不同）。
--   * 评分是“订单级”，按维度聚合前先在 订单×维度 粒度去重。
-- 在 DBeaver 中选中单条语句执行，或由 04_run_queries.py 批量导出结果。
-- =====================================================================
USE olist;

-- ---------------------------------------------------------------------
-- Q1 总收入是多少？随时间如何变化？
-- ---------------------------------------------------------------------
-- 1a 有效订单总收入与订单数
SELECT
  COUNT(*)                                   AS delivered_orders,
  ROUND(SUM(pay_value), 2)                   AS total_gmv
FROM v_sales_order
WHERE order_status = 'delivered';

-- 1b 月度 GMV 与订单量（注意：2016-09 与 2018-09/10 为数据截断月，不能当作真实下滑）
SELECT
  purchase_month,
  COUNT(*)                                   AS orders_cnt,
  ROUND(SUM(COALESCE(pay_value, 0)), 2)      AS gmv
FROM v_sales_order
WHERE order_status = 'delivered'
GROUP BY purchase_month
ORDER BY purchase_month;

-- ---------------------------------------------------------------------
-- Q2 订单总数是多少？随月份如何变化？
-- ---------------------------------------------------------------------
SELECT
  purchase_month,
  COUNT(*)                                                                AS total_orders,
  SUM(order_status = 'delivered')                                         AS delivered_orders,
  SUM(order_status = 'canceled')                                          AS canceled_orders,
  SUM(order_status = 'unavailable')                                       AS unavailable_orders
FROM v_sales_order
GROUP BY purchase_month
ORDER BY purchase_month;

-- 全量状态汇总
SELECT order_status, COUNT(*) AS orders_cnt
FROM orders
GROUP BY order_status
ORDER BY orders_cnt DESC;

-- ---------------------------------------------------------------------
-- Q3 最受欢迎的商品品类（按销售件数）
-- ---------------------------------------------------------------------
SELECT
  COALESCE(category_en, 'unknown')              AS category_en,
  COUNT(*)                                      AS items_sold,
  COUNT(DISTINCT order_id)                      AS orders_cnt,
  ROUND(SUM(item_gmv), 2)                       AS gmv
FROM v_order_item_base
WHERE order_status = 'delivered'
GROUP BY COALESCE(category_en, 'unknown')
ORDER BY items_sold DESC
LIMIT 10;

-- ---------------------------------------------------------------------
-- Q4 平均客单价 AOV 总体，以及按品类、按支付方式的差异
-- ---------------------------------------------------------------------
-- 4a 总体 AOV
SELECT
  ROUND(SUM(pay_value) / COUNT(*), 2)           AS aov,
  ROUND(SUM(pay_value), 2)                      AS gmv,
  COUNT(*)                                      AS orders_cnt
FROM v_sales_order
WHERE order_status = 'delivered';

-- 4b 分品类：品类 GMV / 含该品类订单数 = 品类客单；GMV/件数 = 件均价
--     注意：一个订单含多个品类时，会在每个品类各计一次订单，故各品类订单数之和大于总订单数。
SELECT
  COALESCE(category_en, 'unknown')              AS category_en,
  COUNT(*)                                      AS items_sold,
  COUNT(DISTINCT order_id)                      AS orders_with_category,
  ROUND(SUM(item_gmv), 2)                       AS category_gmv,
  ROUND(SUM(item_gmv) / COUNT(DISTINCT order_id), 2) AS aov_per_order,
  ROUND(SUM(item_gmv) / COUNT(*), 2)            AS avg_item_value
FROM v_order_item_base
WHERE order_status = 'delivered'
GROUP BY COALESCE(category_en, 'unknown')
ORDER BY category_gmv DESC
LIMIT 15;

-- 4c 分主支付方式（每单取金额最大的一笔，避免混合支付重复计单）
SELECT
  COALESCE(main_payment_type, 'unknown')        AS payment_type,
  COUNT(*)                                      AS orders_cnt,
  ROUND(SUM(COALESCE(pay_value, 0)), 2)         AS gmv,
  ROUND(SUM(COALESCE(pay_value, 0)) / COUNT(*), 2) AS aov
FROM v_sales_order
WHERE order_status = 'delivered'
GROUP BY main_payment_type
ORDER BY gmv DESC;

-- ---------------------------------------------------------------------
-- Q5 最活跃的卖家 Top10（按有效订单数）
-- ---------------------------------------------------------------------
SELECT
  seller_id,
  seller_state,
  COUNT(DISTINCT order_id)                      AS orders_cnt,
  COUNT(*)                                      AS items_sold,
  ROUND(SUM(item_gmv), 2)                       AS gmv,
  COUNT(DISTINCT customer_unique_id)            AS customers_cnt
FROM v_order_item_base
WHERE order_status = 'delivered'
GROUP BY seller_id, seller_state
ORDER BY orders_cnt DESC
LIMIT 10;

-- ---------------------------------------------------------------------
-- Q6 卖家评分分布，以及评分与销售表现的关系
-- ---------------------------------------------------------------------
-- 6a 订单评分分布（订单级，一单一条最新评价）
SELECT
  review_score,
  COUNT(*)                                      AS orders_cnt,
  ROUND(100 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct
FROM v_sales_order
WHERE order_status = 'delivered' AND review_score IS NOT NULL
GROUP BY review_score
ORDER BY review_score;

-- 6b 卖家平均评分分层 vs 平均销售规模
WITH seller_order AS (   -- 订单×卖家粒度去重，避免同一订单多商品行把评分重复加权
  SELECT DISTINCT order_id, seller_id, review_score
  FROM v_order_item_base
  WHERE order_status = 'delivered' AND review_score IS NOT NULL
),
seller_rating AS (
  SELECT seller_id,
         COUNT(*)            AS rated_orders,
         AVG(review_score)   AS avg_score
  FROM seller_order
  GROUP BY seller_id
),
seller_sales AS (
  SELECT seller_id,
         COUNT(DISTINCT order_id) AS orders_cnt,
         SUM(item_gmv)            AS gmv
  FROM v_order_item_base
  WHERE order_status = 'delivered'
  GROUP BY seller_id
)
SELECT
  CASE
    WHEN r.avg_score >= 4.5 THEN '5_4.5-5.0'
    WHEN r.avg_score >= 4.0 THEN '4_4.0-4.5'
    WHEN r.avg_score >= 3.0 THEN '3_3.0-4.0'
    WHEN r.avg_score >= 2.0 THEN '2_2.0-3.0'
    ELSE '1_<2.0'
  END                                             AS score_band,
  COUNT(*)                                        AS sellers_cnt,
  ROUND(AVG(r.avg_score), 2)                      AS avg_score,
  ROUND(AVG(s.orders_cnt), 1)                     AS avg_orders_per_seller,
  ROUND(AVG(s.gmv), 2)                            AS avg_gmv_per_seller,
  ROUND(SUM(s.gmv), 2)                            AS total_gmv
FROM seller_rating r
JOIN seller_sales s ON r.seller_id = s.seller_id
GROUP BY score_band
ORDER BY score_band DESC;

-- ---------------------------------------------------------------------
-- Q7 复购客户数量，以及复购客户贡献的销售百分比
-- ---------------------------------------------------------------------
WITH cust AS (
  SELECT
    customer_unique_id,
    COUNT(DISTINCT order_id)  AS orders_cnt,
    SUM(pay_value)            AS gmv
  FROM v_sales_order
  WHERE order_status = 'delivered'
  GROUP BY customer_unique_id
)
SELECT
  COUNT(*)                                                       AS total_customers,
  SUM(orders_cnt >= 2)                                           AS repeat_customers,
  ROUND(100 * SUM(orders_cnt >= 2) / COUNT(*), 2)                 AS repeat_customer_rate_pct,
  ROUND(SUM(CASE WHEN orders_cnt >= 2 THEN gmv ELSE 0 END), 2)   AS repeat_gmv,
  ROUND(100 * SUM(CASE WHEN orders_cnt >= 2 THEN gmv ELSE 0 END)
        / SUM(gmv), 2)                                           AS repeat_gmv_contribution_pct
FROM cust;

-- 客户下单频次分布
SELECT
  CASE WHEN orders_cnt >= 4 THEN '4+' ELSE CAST(orders_cnt AS CHAR) END AS orders_per_customer,
  COUNT(*) AS customers_cnt
FROM (
  SELECT customer_unique_id, COUNT(DISTINCT order_id) AS orders_cnt
  FROM v_sales_order
  WHERE order_status = 'delivered'
  GROUP BY customer_unique_id
) t
GROUP BY orders_per_customer
ORDER BY orders_per_customer;

-- ---------------------------------------------------------------------
-- Q8 商品平均评分，以及评分与销量的关系
-- ---------------------------------------------------------------------
WITH po AS (   -- 订单×商品粒度去重评分
  SELECT DISTINCT product_id, order_id, review_score
  FROM v_order_item_base
  WHERE order_status = 'delivered' AND review_score IS NOT NULL
),
prod_rating AS (
  SELECT product_id, COUNT(*) AS rated_orders, AVG(review_score) AS avg_score
  FROM po GROUP BY product_id
),
prod_sales AS (
  SELECT product_id,
         MAX(COALESCE(category_en, 'unknown')) AS category_en,
         COUNT(*)                              AS items_sold,
         COUNT(DISTINCT order_id)              AS orders_cnt,
         SUM(item_gmv)                         AS gmv
  FROM v_order_item_base
  WHERE order_status = 'delivered'
  GROUP BY product_id
)
SELECT
  CASE
    WHEN r.avg_score >= 4.5 THEN '5_4.5-5.0'
    WHEN r.avg_score >= 4.0 THEN '4_4.0-4.5'
    WHEN r.avg_score >= 3.0 THEN '3_3.0-4.0'
    WHEN r.avg_score >= 2.0 THEN '2_2.0-3.0'
    ELSE '1_<2.0'
  END                                        AS score_band,
  COUNT(*)                                   AS products_cnt,
  ROUND(AVG(s.items_sold), 1)                AS avg_items_sold,
  ROUND(AVG(s.orders_cnt), 1)                AS avg_orders,
  ROUND(AVG(s.gmv), 2)                       AS avg_gmv
FROM prod_rating r
JOIN prod_sales s ON r.product_id = s.product_id
GROUP BY score_band
ORDER BY score_band DESC;

-- ---------------------------------------------------------------------
-- Q9 取消订单数量及其对收入的影响
-- ---------------------------------------------------------------------
-- 9a 取消/不可发货订单数与涉及支付金额（下单口径，可能已退款，非确认收入）
SELECT
  order_status,
  COUNT(*)                          AS orders_cnt,
  ROUND(SUM(pay_value), 2)          AS payment_value
FROM v_sales_order
WHERE order_status IN ('canceled', 'unavailable')
GROUP BY order_status;

-- 9b 取消率
SELECT
  COUNT(*)                                                          AS total_orders,
  SUM(order_status = 'canceled')                                    AS canceled_orders,
  SUM(order_status = 'unavailable')                                 AS unavailable_orders,
  ROUND(100 * SUM(order_status = 'canceled') / COUNT(*), 2)          AS canceled_rate_pct,
  ROUND(100 * SUM(order_status <> 'delivered') / COUNT(*), 2)       AS non_delivered_rate_pct
FROM v_sales_order;

-- 9c 月度取消订单与涉及金额
SELECT
  purchase_month,
  SUM(order_status = 'canceled')                 AS canceled_orders,
  ROUND(SUM(CASE WHEN order_status = 'canceled' THEN pay_value ELSE 0 END), 2) AS canceled_pay_value
FROM v_sales_order
GROUP BY purchase_month
ORDER BY purchase_month;

-- ---------------------------------------------------------------------
-- Q10 最常用的支付方式
-- ---------------------------------------------------------------------
-- 10a 按支付笔数与金额（一笔订单可有多笔，如 代金券+信用卡）
SELECT
  payment_type,
  COUNT(*)                                                       AS payment_rows,
  COUNT(DISTINCT order_id)                                       AS orders_cnt,
  ROUND(SUM(payment_value), 2)                                   AS amount,
  ROUND(100 * SUM(payment_value) / SUM(SUM(payment_value)) OVER (), 2) AS amount_pct
FROM order_payments
GROUP BY payment_type
ORDER BY amount DESC;

-- 10b 按订单“主支付方式”（每单金额最大一笔）
SELECT
  main_payment_type,
  COUNT(*) AS orders_cnt,
  ROUND(100 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS orders_pct
FROM v_sales_order
WHERE order_status = 'delivered'
GROUP BY main_payment_type
ORDER BY orders_cnt DESC;

-- ---------------------------------------------------------------------
-- Q11 收入最高的品类（附销量、客单、评分，用于增收建议）
-- ---------------------------------------------------------------------
WITH cat_sales AS (
  SELECT
    COALESCE(category_en, 'unknown') AS category_en,
    COUNT(*)                         AS items_sold,
    COUNT(DISTINCT order_id)         AS orders_cnt,
    SUM(item_gmv)                    AS gmv
  FROM v_order_item_base
  WHERE order_status = 'delivered'
  GROUP BY COALESCE(category_en, 'unknown')
),
cat_review AS (   -- 订单×品类去重评分
  SELECT category_en, AVG(review_score) AS avg_score
  FROM (
    SELECT DISTINCT order_id,
           COALESCE(category_en, 'unknown') AS category_en,
           review_score
    FROM v_order_item_base
    WHERE order_status = 'delivered' AND review_score IS NOT NULL
  ) d
  GROUP BY category_en
)
SELECT
  s.category_en,
  ROUND(s.gmv, 2)                              AS gmv,
  s.items_sold,
  s.orders_cnt,
  ROUND(s.gmv / s.orders_cnt, 2)               AS aov_per_order,
  ROUND(r.avg_score, 2)                        AS avg_review
FROM cat_sales s
LEFT JOIN cat_review r ON s.category_en = r.category_en
ORDER BY s.gmv DESC
LIMIT 10;

-- ---------------------------------------------------------------------
-- Q12 客户密度最高的地理位置（州 / 城市）
-- ---------------------------------------------------------------------
-- 12a 州：客户数、订单数、GMV
SELECT
  customer_state,
  COUNT(DISTINCT customer_unique_id)  AS customers_cnt,
  COUNT(DISTINCT order_id)            AS orders_cnt,
  ROUND(SUM(pay_value), 2)            AS gmv
FROM v_sales_order
WHERE order_status = 'delivered'
GROUP BY customer_state
ORDER BY customers_cnt DESC;

-- 12b 城市 Top15
SELECT
  customer_state,
  customer_city,
  COUNT(DISTINCT customer_unique_id)  AS customers_cnt,
  COUNT(DISTINCT order_id)            AS orders_cnt,
  ROUND(SUM(pay_value), 2)            AS gmv
FROM v_sales_order
WHERE order_status = 'delivered'
GROUP BY customer_state, customer_city
ORDER BY customers_cnt DESC
LIMIT 15;

-- 12c 州级坐标（关联邮编聚合表，供地图可视化取平均经纬度）
SELECT
  o.customer_state,
  AVG(g.geolocation_lat)  AS lat,
  AVG(g.geolocation_lng)  AS lng,
  COUNT(DISTINCT o.customer_unique_id) AS customers_cnt
FROM v_sales_order o
LEFT JOIN geolocation_zip g
       ON o.customer_zip_code_prefix = g.geolocation_zip_code_prefix
WHERE o.order_status = 'delivered'
GROUP BY o.customer_state
ORDER BY customers_cnt DESC;
