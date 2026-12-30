# Power BI 官方 MCP 配置与首次连接说明

安装微软官方 **Power BI Authoring MCP Server**（原 powerbi-modeling-mcp），用于让 AI 助手通过自然语言帮你建表、建关系、写度量值、校验 DAX、生成模型文档。

- 版本：`1.0.2`（win-x64 独立二进制，不依赖 Node）
- 程序路径：`D:\DataDev\powerbi-authoring-mcp\powerbi-modeling-mcp.exe`
- 工作区配置：`D:\data-analysis-projects\olist\.vscode\mcp.json`
- 官方仓库：<https://github.com/microsoft/powerbi-modeling-mcp>
- 许可协议（首次使用前需自行阅读并同意）：<https://github.com/microsoft/powerbi-modeling-mcp/blob/main/EULA.txt>

> 边界：该 MCP 只能操作**语义模型**（表、列、关系、度量、DAX、刷新、模型文档），**不能自动拖拽生成报表页面和图表**；图表仍需在 Power BI Desktop 画布中制作，或使用本项目的 Streamlit 看板。

---

## 一、在 VS Code 中启用（推荐）

1. 用 VS Code **打开整个 `olist` 文件夹**（不是单个文件），这样 `.vscode\mcp.json` 才会生效：

   ```powershell
   code D:\data-analysis-projects\olist
   ```

2. 打开 GitHub Copilot 对话（VS Code 1.151 已内置 Copilot 相关组件）。首次使用按提示**登录你自己的 GitHub 账号**并完成 Copilot 授权（免费额度即可体验；是否付费由你决定，这一步无法代登录）。
3. VS Code 可能提示“是否允许启动工作区 MCP 服务器 `powerbi-authoring-local`”，选择**允许 / Start**。可在 Copilot 对话的工具列表中确认 `powerbi-modeling-mcp` 已出现。
4. **接受 EULA**（二选一）：
   - 在对话中让助手调用 `accept_eula` 工具，按提示确认；或
   - 自行阅读上面的 EULA 后，把 `.vscode\mcp.json` 的 `args` 改为 `["--start", "--accepteula"]` 后重启 MCP。
   - 未接受前，除接受协议外的工具调用会被服务器阻止。

> 也可以在任意支持 MCP 的客户端（Claude Desktop、其他 Agent 等）中使用同一 exe，配置等价：`command` 指向该 exe，`args` 为 `--start`。

---

## 二、连接到正在运行的 Power BI Desktop

MCP 必须连接到一个**已存在的语义模型**，三种来源任选：Power BI Desktop、Fabric 工作区、PBIP 项目文件夹。本机学习路径用 Power BI Desktop：

1. 打开 **Power BI Desktop**。
2. 先按《PowerBI建模指南.md》把 `analysis\powerbi\data\` 下的 CSV 导入并保存为 `olist.pbix`（只需做一次；建议先保存备份）。
3. 保持该 `.pbix` 处于打开状态。
4. 在 Copilot 对话中输入：

   ```text
   Connect to 'olist' in Power BI Desktop
   ```

   （把 `olist` 换成你实际保存的文件名；也可使用内置命令 `ConnectToPowerBIDesktop`。）

5. 连接成功后即可用自然语言下指令。

### 可直接使用的示例指令

```text
读取当前模型，列出所有表、列和关系，并检查日期表关系是否完整。
```

```text
根据下面的 DAX 文件，在模型中批量创建所有度量值，并把它们放到名为“核心指标”的度量值表中：
（粘贴 度量值.dax 的内容）
```

```text
检查 GMV、AOV、复购率三个度量值的 DAX 上下文转换是否正确，并执行验证查询。
```

```text
为所有表和度量值补充中文说明，并用 Mermaid 生成 ER 关系图文档。
```

> 写操作默认会在每次模型变更前请求确认。让 AI 批量改动前，建议先复制一份 `.pbix` 备份。

---

## 三、与已有产物的对应关系

- 数据：`analysis\powerbi\data\` 下 7 张星型 CSV + `rfm_customers.csv`
- 建模步骤：`analysis\powerbi\PowerBI建模指南.md`
- 现成 DAX：`analysis\powerbi\度量值.dax`
- 数据字典 / ER：`analysis\数据字典.md`、`analysis\ER关系图.md`

推荐顺序：先手工导入 CSV 并建立 `DateKey / customer_id / product_id / seller_id / state` 关系 → 保存 pbix → 再让 MCP 辅助批量建度量和做校验，避免一开始就让 AI 自动改模型。

---

## 四、常见问题

- **找不到 Power BI 实例 / 连接失败**：确认 `.pbix` 已在同一 Windows 用户下的 Power BI Desktop 中打开；Power BI Desktop 与 MCP 均为本机 x64；必要时重启 Power BI Desktop 后再连接。
- **想只读、防止误改**：把 `args` 改为 `["--start", "--readonly"]`。
- **日志与配置目录**：`%LOCALAPPDATA%\Microsoft\powerbi-authoring-mcp`（含 `config.json` 与 `Logs`）。
- **升级版本**：到 <https://github.com/microsoft/powerbi-modeling-mcp/releases> 下载新的 `powerbi-modeling-mcp-win-x64.zip`，解压覆盖 `D:\DataDev\powerbi-authoring-mcp` 即可。
- **不想用 MCP**：不启动它即可，Power BI 与 Streamlit 看板互不依赖；看板启动方式见 `dashboard\README.md`。
