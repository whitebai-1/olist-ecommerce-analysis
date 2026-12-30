@echo off
chcp 65001 >nul
title Olist 电商分析看板 (Streamlit)
cd /d "%~dp0"

echo ============================================================
echo   Olist 电商分析看板启动中...
echo   首次加载约需 5-15 秒，启动后浏览器会自动打开
echo   关闭本窗口即可停止看板服务
echo ============================================================

"D:\data-analysis-projects\.venv\Scripts\python.exe" -m streamlit run app.py --server.port 8501 --server.headless false --browser.gatherUsageStats false

pause
