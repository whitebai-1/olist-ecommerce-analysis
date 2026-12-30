# -*- coding: utf-8 -*-
"""
把 analysis/clean/*.csv 导入本机 MySQL 8（127.0.0.1:3307, 库 olist）。

密码安全：
  * 不在代码/文档/聊天中保存密码；
  * 优先读环境变量 OLIST_MYSQL_PWD；否则运行时 getpass 隐式输入；
  * 仅在当前进程内存中使用。

流程：执行 01_schema.sql 建表 -> 按父表到子表顺序导入 -> COUNT 校验
      -> 执行 02_foreign_keys.sql 建外键 -> 写 output/03_load_report.txt。

运行（在弹出的本机窗口或自己的终端里）：
  D:\\data-analysis-projects\\.venv\\Scripts\\python.exe analysis\\03_load_mysql.py
"""
import os
import sys
import re
import getpass
from pathlib import Path
from urllib.parse import quote_plus

import pandas as pd
from sqlalchemy import create_engine, text

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

BASE = Path(r"D:\data-analysis-projects\olist")
CLEAN = BASE / "analysis" / "clean"
SQLDIR = BASE / "analysis" / "sql"
OUT = BASE / "analysis" / "output"
OUT.mkdir(parents=True, exist_ok=True)

HOST, PORT, USER, DB = "127.0.0.1", 3307, "root", "olist"

# 导入顺序：被依赖的父表在前
LOAD_ORDER = [
    ("category_translation", "category_translation.csv"),
    ("customers", "customers.csv"),
    ("sellers", "sellers.csv"),
    ("geolocation_zip", "geolocation_zip.csv"),
    ("geolocation", "geolocation.csv"),
    ("products", "products.csv"),
    ("orders", "orders.csv"),
    ("order_items", "order_items.csv"),
    ("order_payments", "order_payments.csv"),
    ("order_reviews", "order_reviews.csv"),
]

report = []
LOGF = OUT / "03_load_console.log"
LOGF.write_text("", encoding="utf-8")
def log(msg):
    print(msg, flush=True)
    report.append(str(msg))
    with LOGF.open("a", encoding="utf-8") as f:
        f.write(str(msg) + "\n")

def split_sql(sql_text: str):
    # 去掉 -- 注释行（本项目 SQL 没有字符串内的 --），按分号切分
    lines = []
    for ln in sql_text.splitlines():
        ln = re.sub(r"--.*$", "", ln)
        lines.append(ln)
    cleaned = "\n".join(lines)
    return [s.strip() for s in cleaned.split(";") if s.strip()]

def main():
    pwd = os.environ.get("OLIST_MYSQL_PWD")
    if not pwd:
        pwd = getpass.getpass("请输入 MySQL8 root 密码（输入时不显示）: ")

    # 1) 连接服务并建库
    server_url = f"mysql+pymysql://{USER}:{quote_plus(pwd)}@{HOST}:{PORT}/?charset=utf8mb4"
    eng_server = create_engine(server_url)
    with eng_server.begin() as conn:
        conn.execute(text(
            "CREATE DATABASE IF NOT EXISTS olist "
            "DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"))
    log("[OK] 数据库 olist 已就绪")

    eng = create_engine(
        f"mysql+pymysql://{USER}:{quote_plus(pwd)}@{HOST}:{PORT}/{DB}?charset=utf8mb4",
        pool_recycle=3600)

    # 2) 建表
    schema = (SQLDIR / "01_schema.sql").read_text(encoding="utf-8")
    with eng.begin() as conn:
        for stmt in split_sql(schema):
            conn.execute(text(stmt))
    log("[OK] 01_schema.sql 执行完成，10 张表已重建")

    # 3) 导入数据（全部按字符串读入，空值转 None，由 MySQL 隐式转换日期/数值）
    expected = {}
    for table, fn in LOAD_ORDER:
        fp = CLEAN / fn
        df = pd.read_csv(fp, dtype=str, keep_default_na=True)
        df = df.astype(object).where(pd.notnull(df), None)
        expected[table] = len(df)
        df.to_sql(table, eng, if_exists="append", index=False,
                  method="multi", chunksize=500)
        log(f"[LOAD] {table:24s} {len(df):>8,} 行")

    # 4) COUNT 校验
    log("\n== 行数校验（MySQL COUNT vs CSV） ==")
    all_ok = True
    with eng.connect() as conn:
        for table, _ in LOAD_ORDER:
            db_n = conn.execute(text(f"SELECT COUNT(*) FROM `{table}`")).scalar()
            csv_n = expected[table]
            ok = (db_n == csv_n)
            all_ok &= ok
            log(f"  {'OK' if ok else 'MISMATCH'}  {table:24s} mysql={db_n:>8,} csv={csv_n:>8,}")
    if not all_ok:
        raise RuntimeError("存在行数不一致，已停止建立外键，请检查上方日志。")

    # 5) 外键（逐条执行并报告）
    log("\n== 建立外键 ==")
    fk_sql = (SQLDIR / "02_foreign_keys.sql").read_text(encoding="utf-8")
    fk_ok = 0
    with eng.begin() as conn:
        for stmt in split_sql(fk_sql):
            if not stmt.upper().startswith("ALTER"):
                continue
            try:
                conn.execute(text(stmt))
                m = re.search(r"ADD CONSTRAINT\s+(\w+)", stmt, re.I)
                log(f"  [OK] {m.group(1) if m else stmt[:60]}")
                fk_ok += 1
            except Exception as e:
                log(f"  [FAIL] {stmt[:80]} ... -> {e}")
                raise
    log(f"[OK] 共建立 {fk_ok} 个外键")

    # 6) 外键与索引概览
    with eng.connect() as conn:
        fks = conn.execute(text("""
            SELECT TABLE_NAME, CONSTRAINT_NAME, REFERENCED_TABLE_NAME
            FROM information_schema.KEY_COLUMN_USAGE
            WHERE TABLE_SCHEMA='olist' AND REFERENCED_TABLE_NAME IS NOT NULL
            ORDER BY TABLE_NAME
        """)).fetchall()
        log("\n== olist 库外键清单 ==")
        for t, c, r in fks:
            log(f"  {t}.{c} -> {r}")

    (OUT / "03_load_report.txt").write_text("\n".join(report), encoding="utf-8")
    log("\n全部完成。报告已保存：analysis/output/03_load_report.txt")
    log("现在可在 DBeaver（127.0.0.1:3307, root）中刷新 olist 库查看表与 ER 关系。")

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("\n[错误]", e, file=sys.stderr)
        (OUT / "03_load_error.txt").write_text(
            type(e).__name__ + ": " + str(e), encoding="utf-8")
        raise
    finally:
        input("\n按回车键关闭本窗口...")
