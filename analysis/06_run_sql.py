# -*- coding: utf-8 -*-
"""
在 MySQL olist 库执行分析 SQL 并把每个结果集导出为 CSV + 文本预览。
执行顺序：03_views.sql -> 04_business_12.sql -> 05_rfm_delivery.sql

密码：环境变量 OLIST_MYSQL_PWD 或运行时隐式输入；连续错误最多重试 3 次。
输出：
  analysis/output/query_results/*.csv
  analysis/output/06_results_preview.txt
"""
import os
import re
import sys
import getpass
from pathlib import Path

import pandas as pd
import pymysql

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

BASE = Path(r"D:\data-analysis-projects\olist")
SQLDIR = BASE / "analysis" / "sql"
OUTDIR = BASE / "analysis" / "output" / "query_results"
OUTDIR.mkdir(parents=True, exist_ok=True)
PREVIEW = BASE / "analysis" / "output" / "06_results_preview.txt"

FILES = ["03_views.sql", "04_business_12.sql", "05_rfm_delivery.sql"]

def split_sql(sql_text):
    lines = [re.sub(r"--.*$", "", ln) for ln in sql_text.splitlines()]
    cleaned = "\n".join(lines)
    return [s.strip() for s in cleaned.split(";") if s.strip()]

def connect(pwd):
    return pymysql.connect(host="127.0.0.1", port=3307, user="root",
                           password=pwd, database="olist", charset="utf8mb4",
                           autocommit=True)

def main():
    pwd = os.environ.get("OLIST_MYSQL_PWD")
    conn = None
    if pwd:
        try:
            conn = connect(pwd)
        except Exception as e:
            print("环境变量密码连接失败：", e)
            conn = None
    tries = 0
    while conn is None:
        tries += 1
        if tries > 3:
            print("密码错误次数过多，已退出。可重新运行本脚本。")
            sys.exit(1)
        pwd = getpass.getpass(f"请输入 MySQL root 密码（第 {tries} 次，输入不显示）: ")
        try:
            conn = connect(pwd)
        except pymysql.err.OperationalError as e:
            print("连接失败：", e.args[1] if len(e.args) > 1 else e)
            conn = None

    preview = []
    def emit(s=""):
        print(s)
        preview.append(str(s))

    for fname in FILES:
        fp = SQLDIR / fname
        stmts = split_sql(fp.read_text(encoding="utf-8"))
        emit("\n" + "=" * 78)
        emit(f"文件 {fname}：{len(stmts)} 条语句")
        emit("=" * 78)
        idx = 0
        for stmt in stmts:
            idx += 1
            head = " ".join(stmt.split())[:90]
            cur = conn.cursor()
            try:
                cur.execute(stmt)
            except Exception as e:
                emit(f"\n[SQL 错误] {fname} 第{idx}条: {head}")
                emit(f"  {type(e).__name__}: {e}")
                cur.close()
                raise
            if cur.description is not None:
                cols = [d[0] for d in cur.description]
                rows = cur.fetchall()
                df = pd.DataFrame(rows, columns=cols)
                tag = f"{fname.split('_')[0]}_{idx:02d}"
                csv_path = OUTDIR / f"{tag}.csv"
                df.to_csv(csv_path, index=False, encoding="utf-8-sig")
                emit(f"\n[{tag}] {head}")
                emit(f"  -> {len(df)} 行, 已保存 {csv_path.name}")
                with pd.option_context("display.max_columns", None,
                                       "display.width", 200,
                                       "display.max_colwidth", 38):
                    emit(df.head(12).to_string(index=False))
            else:
                emit(f"[OK] {fname}#{idx:02d} 执行成功（{head}...）")
            cur.close()

    PREVIEW.write_text("\n".join(preview), encoding="utf-8")
    emit("\n\n全部查询完成。预览：" + str(PREVIEW))
    emit("CSV 结果目录：" + str(OUTDIR))
    conn.close()

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("\n[致命错误]", type(e).__name__, e)
        (BASE / "analysis" / "output" / "06_run_error.txt").write_text(
            type(e).__name__ + ": " + str(e), encoding="utf-8")
        raise
    finally:
        input("\n按回车键关闭窗口...")
