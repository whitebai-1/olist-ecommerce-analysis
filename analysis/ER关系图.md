# Olist ER 关系图

## Mermaid ER 图（可在 VS Code Mermaid 插件 / Typora / <https://mermaid.live> 渲染）

```mermaid
erDiagram
  category_translation ||--o{ products : "品类映射"
  customers ||--o{ orders : "下单"
  orders ||--|{ order_items : "包含商品行"
  orders ||--|{ order_payments : "支付"
  orders ||--o{ order_reviews : "评价"
  products ||--o{ order_items : "被购买"
  sellers ||--o{ order_items : "售出"
  geolocation_zip ||..o{ customers : "邮编逻辑关联"
  geolocation_zip ||..o{ sellers : "邮编逻辑关联"

  customers {
    char(32) customer_id PK
    char(32) customer_unique_id
    char(5) customer_zip_code_prefix
    char(2) customer_state
  }
  orders {
    char(32) order_id PK
    char(32) customer_id FK
    varchar order_status
    datetime order_purchase_timestamp
    datetime order_delivered_customer_date
  }
  order_items {
    char(32) order_id PK,FK
    int order_item_id PK
    char(32) product_id FK
    char(32) seller_id FK
    decimal price
    decimal freight_value
  }
  order_payments {
    char(32) order_id PK,FK
    int payment_sequential PK
    varchar payment_type
    decimal payment_value
  }
  order_reviews {
    bigint review_row_id PK
    char(32) review_id
    char(32) order_id FK
    tinyint review_score
  }
  products {
    char(32) product_id PK
    varchar product_category_name FK
    varchar product_category_name_english
  }
  sellers {
    char(32) seller_id PK
    char(5) seller_zip_code_prefix
    char(2) seller_state
  }
  category_translation {
    varchar product_category_name PK
    varchar product_category_name_english
  }
  geolocation_zip {
    char(5) geolocation_zip_code_prefix PK
    decimal geolocation_lat
    decimal geolocation_lng
    char(2) geolocation_state
  }
```

## 在 DBeaver 中生成可交互 ER 图

1. 左侧数据库导航展开 `olist` → 表，选中全部 10 张表（点第一张，Shift+点最后一张）。
2. 右键 → **ER 图 / View Diagram**（或按 `Ctrl+Shift+D` 类快捷键，版本不同菜单名为“ER Diagram”）。
3. 可拖动表布局；实线为已建外键，邮编虚线关系因未建强制外键不会自动连线，属正常。
4. 用右上角导出按钮可导出 PNG/PDF。仓库自带的参考图为项目根目录 `Dataset-relationship.png`。

> 基数读法：`||--o{` 表示“一（必选）对零或多”；`||--|{` 表示“一对多且子表至少一条”。