-- =============================================================
-- 外键 / 关联键（数据导入并校验行数后执行）
-- 说明：
--  * 交易核心链路的孤儿键已在 01_profile.py 中验证为 0，可直接建外键。
--  * products.product_category_name 允许为空(610行)，空值不触发外键。
--  * 客户/卖家邮编在聚合地理表中有极少量缺失(278/7)，属于“字典不全”，
--    因此邮编只建索引、不建强制外键，避免地理字典缺失导致约束失败。
-- =============================================================
USE olist;

ALTER TABLE orders
  ADD CONSTRAINT fk_orders_customer
  FOREIGN KEY (customer_id) REFERENCES customers(customer_id);

ALTER TABLE order_items
  ADD CONSTRAINT fk_items_order
  FOREIGN KEY (order_id) REFERENCES orders(order_id);

ALTER TABLE order_items
  ADD CONSTRAINT fk_items_product
  FOREIGN KEY (product_id) REFERENCES products(product_id);

ALTER TABLE order_items
  ADD CONSTRAINT fk_items_seller
  FOREIGN KEY (seller_id) REFERENCES sellers(seller_id);

ALTER TABLE order_payments
  ADD CONSTRAINT fk_payments_order
  FOREIGN KEY (order_id) REFERENCES orders(order_id);

ALTER TABLE order_reviews
  ADD CONSTRAINT fk_reviews_order
  FOREIGN KEY (order_id) REFERENCES orders(order_id);

ALTER TABLE products
  ADD CONSTRAINT fk_products_category
  FOREIGN KEY (product_category_name)
  REFERENCES category_translation(product_category_name);
