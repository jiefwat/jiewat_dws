# DingMemo 成熟项目体系

DingMemo 不再按“生成一组 HTML 报告”来治理，而按成熟企业内部工作平台来治理。系统分为 6 层、8 个能力域、5 个质量门禁。

## 6 层架构

1. **Connectors**：只负责读取 dws 和本地文件，不做业务判断。
2. **Evidence Core**：负责归一化、清洗、证据索引、引用定位。
3. **Domain Intelligence**：负责项目、人员、风险、会议、关系图分析。
4. **Experience Surfaces**：负责员工、老板、项目负责人、汇报对象的工作台。
5. **Workflow & Governance**：负责待办草稿、写回预览、质量门禁和安全规则。
6. **Product Runtime**：负责 CLI、suite、local API、软件壳和打包。

## 8 个能力域

- 采集连接器：`dws_client`、`collectors`、`enrichment`
- 证据湖：`normalize`、`signals`、`professional_audit`、`search_index`
- 身份与关系：`identity_layer`、`person_graph`、`entity_network`
- 分析引擎：`professional_analysis`、`project_entities`、`meeting_brief`、`narrative_summary`
- 角色工作台：`employee_workbench`、`boss_workbench`、`briefing_report`
- 执行工作流：`actionable_workpack`、`execution_queue`
- 治理安全：`safety`、`signals`、`run_evaluation`
- 产品运行态：`cli`、`suite`、`software_app`、`system_console`

## 5 个质量门禁

- 证据覆盖：核心报告必须有审计证据、项目、任务账本。
- 结论可追溯：结论页必须连接项目、风险、owner、证据。
- 弱信号过滤：短句、闲聊、附件 ID 不进入管理结论。
- 写回安全：所有写回默认 `preview_only`，必须人工确认。
- 回归测试：核心命令和报告生成必须有 pytest 覆盖。

## 当前落地产物

运行：

```bash
PYTHONPATH=src python3 -m dingmemo maturity-operating-system --run-dir runs/<run>
```

输出：

- `reports/maturity_operating_system.json`
- `reports/maturity_operating_system.html`

该报告会被 `full-suite`、`system-console` 和 `app/workos.html` 自动识别。

## 后续重构顺序

1. 固化 `EvidenceRecord`、`EntityRegistry`、`ActionDraft` 三个核心契约。
2. 把分析逻辑从 HTML 模块中抽出，形成 `analyzers -> view_models -> renderers`。
3. 执行队列从 preview 草稿升级为带审批、状态和回流的工作流。
4. 建立跨 run 长期记忆和趋势评估。
5. 补齐观测、安全分级、导出策略和产品级权限边界。
