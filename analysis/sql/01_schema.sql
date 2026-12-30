-- =============================================================
-- Olist 巴西电商项目 · MySQL 8 建表脚本（端口 3307，库 olist）
-- 可在 DBeaver / mysql CLI 中直接整段执行。
-- 重复执行会先 DROP 本项目的 10 张表再重建（仅影响这些教学表）。
-- =============================================================

CREATE DATABASE IF NOT EXISTS olist
  DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE olist;

SET FOREIGN_KEY_CHECKS = 0;

DROP TABLE IF EXISTS order_reviews;
DROP TABLE IF EXISTS order_payments;
DROP TABLE IF EXISTS order_items;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS products;
DROP TABLE IF EXISTS geolocation;
DROP TABLE IF EXISTS geolocation_zip;
DROP TABLE IF EXISTS sellers;
DROP TABLE IF EXISTS customers;
DROP TABLE IF EXISTS category_translation;

SET FOREIGN_KEY_CHECKS = 1;

-- 1. 品类翻译字典 ------------------------------------------------
CREATE TABLE category_translation (
  product_category_name         VARCHAR(100) NOT NULL COMMENT '葡语品类名',
  product_category_name_english VARCHAR(100) NOT NULL COMMENT '英语品类名',
  PRIMARY KEY (product_category_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='品类翻译表';

-- 2. 卖家 --------------------------------------------------------
CREATE TABLE sellers (
  seller_id              CHAR(32) NOT NULL COMMENT '卖家ID',
  seller_zip_code_prefix CHAR(5)           COMMENT '卖家邮编前缀(5位文本)',
  seller_city            VARCHAR(100)      COMMENT '卖家城市',
  seller_state           CHAR(2)           COMMENT '卖家州缩写',
  PRIMARY KEY (seller_id),
  KEY idx_sellers_zip (seller_zip_code_prefix),
  KEY idx_sellers_state (seller_state)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='卖家表';

-- 3. 客户 --------------------------------------------------------
CREATE TABLE customers (
  customer_id              CHAR(32) NOT NULL COMMENT '客户每单ID(同一人不同单不同)',
  customer_unique_id       CHAR(32) NOT NULL COMMENT '客户唯一ID(复购分析用它)',
  customer_zip_code_prefix CHAR(5)           COMMENT '客户邮编前缀',
  customer_city            VARCHAR(100)      COMMENT '客户城市',
  customer_state           CHAR(2)           COMMENT '客户州缩写',
  PRIMARY KEY (customer_id),
  KEY idx_customers_unique (customer_unique_id),
  KEY idx_customers_zip (customer_zip_code_prefix),
  KEY idx_customers_state (customer_state)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='客户表';

-- 4. 地理明细（一个邮编多行，已整行去重；不设单一主键） ----------
CREATE TABLE geolocation (
  geolocation_zip_code_prefix CHAR(5)      NOT NULL COMMENT '邮编前缀',
  geolocation_lat             DECIMAL(10,6)         COMMENT '纬度',
  geolocation_lng             DECIMAL(10,6)         COMMENT '经度',
  geolocation_city            VARCHAR(100)          COMMENT '城市',
  geolocation_state           CHAR(2)               COMMENT '州',
  KEY idx_geo_zip (geolocation_zip_code_prefix)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='地理明细(同邮编多行)';

-- 5. 地理邮编聚合维度（一个邮编一行） ----------------------------
CREATE TABLE geolocation_zip (
  geolocation_zip_code_prefix CHAR(5) NOT NULL COMMENT '邮编前缀',
  geolocation_lat             DECIMAL(10,6)    COMMENT '平均纬度',
  geolocation_lng             DECIMAL(10,6)    COMMENT '平均经度',
  geolocation_city            VARCHAR(100)     COMMENT '代表城市(众数)',
  geolocation_state           CHAR(2)          COMMENT '代表州(众数)',
  PRIMARY KEY (geolocation_zip_code_prefix)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='地理邮编聚合维度';

-- 6. 商品 --------------------------------------------------------
CREATE TABLE products (
  product_id                 CHAR(32) NOT NULL COMMENT '商品ID',
  product_category_name      VARCHAR(100)      COMMENT '葡语品类名(610行为空)',
  product_name_lenght        INT               COMMENT '商品名长度',
  product_description_lenght INT               COMMENT '描述长度',
  product_photos_qty         INT               COMMENT '图片数量',
  product_weight_g           INT               COMMENT '重量(克)',
  product_length_cm          INT               COMMENT '长(cm)',
  product_height_cm          INT               COMMENT '高(cm)',
  product_width_cm           INT               COMMENT '宽(cm)',
  product_category_name_english VARCHAR(100)  COMMENT '英语品类名(清洗补齐)',
  PRIMARY KEY (product_id),
  KEY idx_products_cat (product_category_name),
  KEY idx_products_cat_en (product_category_name_english)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='商品表';

-- 7. 订单主表 ----------------------------------------------------
CREATE TABLE orders (
  order_id                      CHAR(32) NOT NULL COMMENT '订单ID',
  customer_id                   CHAR(32) NOT NULL COMMENT '下单客户ID(关联customers)',
  order_status                  VARCHAR(20)       COMMENT '订单状态',
  order_purchase_timestamp      DATETIME          COMMENT '下单时间',
  order_approved_at             DATETIME          COMMENT '支付批准时间',
  order_delivered_carrier_date  DATETIME          COMMENT '交付物流商时间',
  order_delivered_customer_date DATETIME          COMMENT '客户签收时间',
  order_estimated_delivery_date DATETIME          COMMENT '预计送达时间',
  PRIMARY KEY (order_id),
  KEY idx_orders_customer (customer_id),
  KEY idx_orders_status (order_status),
  KEY idx_orders_purchase (order_purchase_timestamp)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='订单主表';

-- 8. 订单商品明细（一单多行） ------------------------------------
CREATE TABLE order_items (
  order_id            CHAR(32) NOT NULL COMMENT '订单ID',
  order_item_id       INT      NOT NULL COMMENT '订单内行号',
  product_id          CHAR(32) NOT NULL COMMENT '商品ID',
  seller_id           CHAR(32) NOT NULL COMMENT '卖家ID',
  shipping_limit_date DATETIME          COMMENT '发货截止时间',
  price               DECIMAL(12,2)    COMMENT '商品单价',
  freight_value       DECIMAL(12,2)    COMMENT '运费',
  PRIMARY KEY (order_id, order_item_id),
  KEY idx_items_product (product_id),
  KEY idx_items_seller (seller_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='订单商品明细表';

-- 9. 支付（一单可多笔/分期） -------------------------------------
CREATE TABLE order_payments (
  order_id            CHAR(32) NOT NULL COMMENT '订单ID',
  payment_sequential  INT      NOT NULL COMMENT '支付序号',
  payment_type        VARCHAR(20)       COMMENT '支付方式',
  payment_installments INT              COMMENT '分期数',
  payment_value       DECIMAL(12,2)     COMMENT '该笔支付金额',
  PRIMARY KEY (order_id, payment_sequential),
  KEY idx_pay_type (payment_type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='订单支付表';

-- 10. 评价（review_id/order_id 均可能重复，用代理主键） ----------
CREATE TABLE order_reviews (
  review_row_id           BIGINT NOT NULL AUTO_INCREMENT COMMENT '代理主键',
  review_id               CHAR(32)              COMMENT '评价ID(可重复)',
  order_id                CHAR(32) NOT NULL     COMMENT '订单ID',
  review_score            TINYINT               COMMENT '评分1-5',
  review_comment_title    TEXT                  COMMENT '评价标题',
  review_comment_message  TEXT                  COMMENT '评价内容',
  review_creation_date    DATETIME              COMMENT '评价创建时间',
  review_answer_timestamp DATETIME              COMMENT '商家回复时间',
  PRIMARY KEY (review_row_id),
  KEY idx_reviews_review (review_id),
  KEY idx_reviews_order (order_id),
  KEY idx_reviews_score (review_score)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='订单评价表';
