-- =====================================================================
-- Olist 补充分析：RFM 客户分层 + 配送时长与差评关系（MySQL 8）
-- 依赖：03_views.sql 中的 v_sales_order。
-- =====================================================================
USE olist;

-- ---------------------------------------------------------------------
-- A. RFM 客户分层
--    R(Recency) ：距快照日最近一次购买间隔，越小越好，五分位打分。
--    F(Frequency)：有效订单数。Olist 复购极少、F 高度偏态（绝大多数=1），
--                  若用 NTILE 会把同样是 1 单的客户强行拆到不同桶，故用业务规则打分。
--    M(Monetary)：累计支付金额，五分位打分。
--    快照日 = 数据中最后一个购买日的次日（避免使用真实今天导致 R 全部偏大）。
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW v_rfm_customers AS
WITH base AS (
  SELECT
    customer_unique_id,
    MAX(purchase_date)              AS last_purchase_date,
    COUNT(DISTINCT order_id)        AS frequency,
    SUM(pay_value)                  AS monetary
  FROM v_sales_order
  WHERE order_status = 'delivered'
  GROUP BY customer_unique_id
),
snap AS (
  SELECT DATE_ADD(MAX(purchase_date), INTERVAL 1 DAY) AS snapshot_date
  FROM v_sales_order
  WHERE order_status = 'delivered'
),
calc AS (
  SELECT
    b.customer_unique_id,
    b.last_purchase_date,
    DATEDIFF(s.snapshot_date, b.last_purchase_date) AS recency_days,
    b.frequency,
    b.monetary,
    NTILE(5) OVER (ORDER BY DATEDIFF(s.snapshot_date, b.last_purchase_date) ASC) AS r_score_raw,
    NTILE(5) OVER (ORDER BY b.monetary ASC) AS m_score
  FROM base b CROSS JOIN snap s
)
SELECT
  customer_unique_id,
  last_purchase_date,
  recency_days,
  frequency,
  ROUND(monetary, 2) AS monetary,
  (6 - r_score_raw)  AS r_score,   -- 最近购买(R天数小) -> 5 分
  CASE
    WHEN frequency >= 3 THEN 5
    WHEN frequency = 2  THEN 4
    ELSE 1
  END AS f_score,
  m_score,
  CASE WHEN (6 - r_score_raw) >= 4 THEN 1 ELSE 0 END AS high_r,
  CASE WHEN frequency >= 2         THEN 1 ELSE 0 END AS high_f,
  CASE WHEN m_score >= 4           THEN 1 ELSE 0 END AS high_m,
  CASE
    WHEN (6 - r_score_raw) >= 4 AND frequency >= 2 AND m_score >= 4 THEN '重要价值客户'
    WHEN (6 - r_score_raw) >= 4 AND frequency <  2 AND m_score >= 4 THEN '重要发展客户'
    WHEN (6 - r_score_raw) <  4 AND frequency >= 2 AND m_score >= 4 THEN '重要保持客户'
    WHEN (6 - r_score_raw) <  4 AND frequency <  2 AND m_score >= 4 THEN '重要挽留客户'
    WHEN (6 - r_score_raw) >= 4 AND frequency >= 2 AND m_score <  4 THEN '一般价值客户'
    WHEN (6 - r_score_raw) >= 4 AND frequency <  2 AND m_score <  4 THEN '一般发展客户'
    WHEN (6 - r_score_raw) <  4 AND frequency >= 2 AND m_score <  4 THEN '一般保持客户'
    ELSE '一般挽留客户'
  END AS rfm_segment
FROM calc;

-- A1. 各分层客户数、占比、GMV 贡献
SELECT
  rfm_segment,
  COUNT(*)                                                       AS customers_cnt,
  ROUND(100 * COUNT(*) / SUM(COUNT(*)) OVER (), 2)               AS customer_pct,
  ROUND(AVG(recency_days), 1)                                    AS avg_recency_days,
  ROUND(AVG(frequency), 2)                                       AS avg_frequency,
  ROUND(AVG(monetary), 2)                                        AS avg_monetary,
  ROUND(SUM(monetary), 2)                                        AS total_gmv,
  ROUND(100 * SUM(monetary) / SUM(SUM(monetary)) OVER (), 2)      AS gmv_pct
FROM v_rfm_customers
GROUP BY rfm_segment
ORDER BY total_gmv DESC;

-- A2. R/F/M 打分分布（检查分桶是否合理）
SELECT 'R' AS metric, r_score AS score, COUNT(*) AS cnt FROM v_rfm_customers GROUP BY r_score
UNION ALL
SELECT 'F', f_score, COUNT(*) FROM v_rfm_customers GROUP BY f_score
UNION ALL
SELECT 'M', m_score, COUNT(*) FROM v_rfm_customers GROUP BY m_score
ORDER BY metric, score;

-- ---------------------------------------------------------------------
-- B. 配送时长 与 差评（review_score<=2 视为差评）
--    仅统计已签收且有订单级评分的订单。
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW v_delivery_review AS
SELECT
  order_id,
  delivery_days,
  delay_days,
  review_score,
  CASE WHEN review_score <= 2 THEN 1 ELSE 0 END AS is_bad_review,
  CASE
    WHEN delivery_days <= 3  THEN '01_0-3天'
    WHEN delivery_days <= 7  THEN '02_4-7天'
    WHEN delivery_days <= 14 THEN '03_8-14天'
    WHEN delivery_days <= 21 THEN '04_15-21天'
    WHEN delivery_days <= 30 THEN '05_22-30天'
    ELSE '06_30天以上'
  END AS delivery_bin,
  CASE WHEN delay_days > 0 THEN '延迟送达(晚于预计)' ELSE '准时或提前' END AS delay_flag
FROM v_sales_order
WHERE order_status = 'delivered'
  AND delivery_days IS NOT NULL
  AND review_score IS NOT NULL;

-- B1. 按配送时长分箱：单量、平均评分、差评率
SELECT
  delivery_bin,
  COUNT(*)                                   AS orders_cnt,
  ROUND(AVG(delivery_days), 1)               AS avg_delivery_days,
  ROUND(AVG(review_score), 2)                AS avg_score,
  SUM(is_bad_review)                         AS bad_reviews,
  ROUND(100 * AVG(is_bad_review), 2)         AS bad_review_rate_pct
FROM v_delivery_review
GROUP BY delivery_bin
ORDER BY delivery_bin;

-- B2. 延迟 vs 准时：差评率对比
SELECT
  delay_flag,
  COUNT(*)                                   AS orders_cnt,
  ROUND(AVG(delivery_days), 1)               AS avg_delivery_days,
  ROUND(AVG(review_score), 2)                AS avg_score,
  ROUND(100 * AVG(is_bad_review), 2)         AS bad_review_rate_pct
FROM v_delivery_review
GROUP BY delay_flag
ORDER BY delay_flag;

-- B3. 配送时长与评分的相关关系（分组明细，供 Python 计算 Pearson 相关系数与画图）
SELECT
  ROUND(delivery_days, 1) AS delivery_day_bucket,
  COUNT(*)                AS orders_cnt,
  AVG(review_score)       AS avg_score,
  AVG(is_bad_review)      AS bad_rate
FROM v_delivery_review
GROUP BY ROUND(delivery_days, 1)
HAVING COUNT(*) >= 30
ORDER BY delivery_day_bucket;
