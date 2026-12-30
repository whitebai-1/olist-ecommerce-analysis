-- =============================================================
-- Olist 分析视图层（MySQL 8，库 olist）
-- 设计目标：先解决三对多关系，再做指标，避免 JOIN 后金额/行数翻倍。
--   1) v_order_payment       ：支付按订单聚合（一单可多笔/分期/混合支付）
--   2) v_order_review_latest ：评价按订单取最新一条（review_id/order_id 可重复）
--   3) v_sales_order         ：订单级销售宽表，一行一个订单（GMV/AOV/复购/RFM/配送）
--   4) v_order_item_base     ：商品明细级宽表，一行一个商品行（品类/卖家拆解）
-- 重复执行使用 CREATE OR REPLACE VIEW。
-- =============================================================
USE olist;

-- 1) 订单支付聚合 ----------------------------------------------
CREATE OR REPLACE VIEW v_order_payment AS
SELECT
  order_id,
  SUM(payment_value) AS pay_value,
  COUNT(*)           AS payment_rows,
  MAX(CASE WHEN rn = 1 THEN payment_type END) AS main_payment_type,
  SUM(CASE WHEN payment_type = 'credit_card' THEN payment_value ELSE 0 END) AS credit_card_value,
  SUM(CASE WHEN payment_type = 'boleto'      THEN payment_value ELSE 0 END) AS boleto_value,
  SUM(CASE WHEN payment_type = 'voucher'     THEN payment_value ELSE 0 END) AS voucher_value,
  SUM(CASE WHEN payment_type = 'debit_card'  THEN payment_value ELSE 0 END) AS debit_card_value
FROM (
  SELECT
    order_id, payment_type, payment_value, payment_sequential,
    ROW_NUMBER() OVER (
      PARTITION BY order_id
      ORDER BY payment_value DESC, payment_sequential ASC
    ) AS rn
  FROM order_payments
) t
GROUP BY order_id;

-- 2) 订单最新评价（一单多条时取回复时间最新的一条） -------------
CREATE OR REPLACE VIEW v_order_review_latest AS
SELECT
  review_row_id, review_id, order_id, review_score,
  review_comment_title, review_comment_message,
  review_creation_date, review_answer_timestamp
FROM (
  SELECT
    r.*,
    ROW_NUMBER() OVER (
      PARTITION BY order_id
      ORDER BY review_answer_timestamp DESC,
               review_creation_date DESC,
               review_row_id DESC
    ) AS rn
  FROM order_reviews r
) x
WHERE rn = 1;

-- 3) 订单级销售宽表 --------------------------------------------
--    含全部状态订单；统计有效 GMV 时 WHERE order_status='delivered'。
CREATE OR REPLACE VIEW v_sales_order AS
SELECT
  o.order_id,
  o.customer_id,
  c.customer_unique_id,
  c.customer_city,
  c.customer_state,
  c.customer_zip_code_prefix,
  o.order_status,
  o.order_purchase_timestamp,
  DATE(o.order_purchase_timestamp) AS purchase_date,
  DATE_FORMAT(o.order_purchase_timestamp, '%Y-%m') AS purchase_month,
  o.order_delivered_customer_date,
  o.order_estimated_delivery_date,
  CASE
    WHEN o.order_status = 'delivered'
         AND o.order_delivered_customer_date IS NOT NULL
    THEN TIMESTAMPDIFF(SECOND, o.order_purchase_timestamp,
                            o.order_delivered_customer_date) / 86400.0
  END AS delivery_days,
  CASE
    WHEN o.order_delivered_customer_date IS NOT NULL
         AND o.order_estimated_delivery_date IS NOT NULL
    THEN DATEDIFF(o.order_delivered_customer_date,
                  o.order_estimated_delivery_date)
  END AS delay_days,
  p.pay_value,
  p.payment_rows,
  p.main_payment_type,
  r.review_score
FROM orders o
LEFT JOIN customers c
       ON o.customer_id = c.customer_id
LEFT JOIN v_order_payment p
       ON o.order_id = p.order_id
LEFT JOIN v_order_review_latest r
       ON o.order_id = r.order_id;

-- 4) 商品明细级宽表（用于品类/卖家/商品维度） -------------------
--    注意：订单级字段(pay_value/review_score)在一个订单多个商品行上重复，
--    因此本视图只能对 item 自己的金额 price+freight 求和，
--    不能 SUM(pay_value)，否则会按商品行数翻倍。
CREATE OR REPLACE VIEW v_order_item_base AS
SELECT
  oi.order_id,
  oi.order_item_id,
  oi.product_id,
  oi.seller_id,
  oi.shipping_limit_date,
  oi.price,
  oi.freight_value,
  oi.price + oi.freight_value AS item_gmv,
  o.order_status,
  o.order_purchase_timestamp,
  DATE_FORMAT(o.order_purchase_timestamp, '%Y-%m') AS purchase_month,
  c.customer_unique_id,
  c.customer_state,
  c.customer_city,
  p.product_category_name            AS category_pt,
  p.product_category_name_english    AS category_en,
  s.seller_state,
  s.seller_city,
  r.review_score
FROM order_items oi
JOIN orders o
       ON oi.order_id = o.order_id
LEFT JOIN customers c
       ON o.customer_id = c.customer_id
LEFT JOIN products p
       ON oi.product_id = p.product_id
LEFT JOIN sellers s
       ON oi.seller_id = s.seller_id
LEFT JOIN v_order_review_latest r
       ON oi.order_id = r.order_id;

-- 校验：两个视图行数应分别等于 orders(99,441) 与 order_items(112,650)
-- SELECT COUNT(*) FROM v_sales_order;
-- SELECT COUNT(*) FROM v_order_item_base;
