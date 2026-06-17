# DingMemo

DingMemo 是一个本地优先的钉钉工作记忆 Agent，基于本机已登录的 `dws` CLI 读取钉钉可访问留痕，生成个人助手、员工画像、项目驾驶舱报告。


## 软件入口：DingMemo Work OS

DingMemo 不只是生成 HTML 报告。推荐把它当成本地软件运行：`run` 是一次数据实例，模块是系统功能，HTML/Markdown/CSV 是模块产物。

生成本地 App 壳：

```bash
RUN=runs/<目录>
PYTHONPATH=src python3 -m dingmemo full-suite --run-dir "$RUN" --query "一周专业工作审计" --search-query "BI Agent" --search-limit 12
PYTHONPATH=src python3 -m dingmemo app-build --active-run "$RUN" --out app
```

打开：

- `app/index.html`：软件入口，包含工作台、运行实例、功能模块、结果报告、API/数据契约。
- `app/app_state.json`：软件状态 JSON，可被桌面端或 Web 服务复用。

如果需要本地 API 服务，可直接启动：

```bash
PYTHONPATH=src python3 -m dingmemo serve --root . --active-run "$RUN" --host 127.0.0.1 --port 8765
```

主要 API：

- `/api/app`：当前软件状态。
- `/api/runs`：本地 run 列表。
- `/api/runs/<run_id>`：单个 run 的指标和模块。
- `/api/file/<path>`：读取 root 内的本地报告/JSON 文件。


## 成熟项目体系

DingMemo 按成熟企业工作平台治理，而不是按 HTML 报告集合治理。核心体系文档见 `docs/architecture/mature-project-system.md`。

生成成熟度与架构报告：

```bash
PYTHONPATH=src python3 -m dingmemo maturity-operating-system --run-dir runs/<目录>
```

输出 `reports/maturity_operating_system.html`，并会被 `full-suite`、系统功能台和软件结果中心自动识别。

## 安全模型

- 默认只读：不会发送消息、改文档、删数据、处理审批或变更权限。
- 所有 `dws` 调用强制 `--format json`，并写入 `artifacts/audit/`。
- 采集以 mode/query/days/limit 限定范围，原始数据留存在本地 `runs/`。
- 报告默认基于可访问数据，不代表绕过企业权限或完整全量事实。

## 快速开始

```bash
python3 -m pytest -q
PYTHONPATH=src python3 -m dingmemo doctor
PYTHONPATH=src python3 -m dingmemo capability-matrix --out artifacts/capabilities
PYTHONPATH=src python3 -m dingmemo demo --out runs/demo
PYTHONPATH=src python3 -m dingmemo smoke --out artifacts/smoke
```

## 采集示例

先生成 dry plan，不访问真实业务数据：

```bash
PYTHONPATH=src python3 -m dingmemo collect --mode project --query "某项目" --days 14 --limit 20
```

确认范围后才执行 live 采集：

```bash
PYTHONPATH=src python3 -m dingmemo collect --mode project --query "某项目" --days 14 --limit 20 --live
PYTHONPATH=src python3 -m dingmemo analyze --run-dir runs/<生成的目录> --query "某项目"
```

## 视角

- `self`：个人助手，聚合我的日程、待办、日志、审批、会议纪要和消息线索。
- `person`：员工画像，围绕指定员工搜索可访问组织、沟通、文档、日程线索。
- `project`：项目驾驶舱，围绕项目关键词跨消息、文档、会议、日志、待办还原进展。

## 模块自检

`smoke` 会验证 dws 登录、schema、能力矩阵、三种采集计划、demo 归一化与报告生成，并输出系统缺口清单。

```bash
PYTHONPATH=src python3 -m dingmemo smoke --out artifacts/smoke
```

输出：

- `artifacts/smoke/smoke_report.md`
- `artifacts/smoke/smoke_report.json`


## 知识图谱与运行质检

`analyze` 现在除了生成 `report.md` / `report.html` / `summary.json`，还会生成实体知识图谱：

- `reports/graph.md`
- `reports/graph.json`

运行质量检查用于判断一次采集是否有错误工件、空结果、来源覆盖缺口和补采建议：

```bash
PYTHONPATH=src python3 -m dingmemo inspect-run --run-dir runs/<生成的目录>
```

输出：

- `reports/inspection.md`
- `reports/inspection.json`

推荐工作流：

```bash
PYTHONPATH=src python3 -m dingmemo collect --mode project --query "某项目" --days 14 --limit 20 --live
PYTHONPATH=src python3 -m dingmemo inspect-run --run-dir runs/<生成的目录>
PYTHONPATH=src python3 -m dingmemo analyze --run-dir runs/<生成的目录> --query "某项目"
```

## 多角度画像

`multi-angle` 会基于一次采集 run 同时生成人的画像、项目进展、多维度信息、建议动作和数据质量提示。

```bash
PYTHONPATH=src python3 -m dingmemo multi-angle --run-dir runs/<生成的目录> --query "我的一天多角度工作画像"
```

输出：

- `reports/multi_angle.html`
- `reports/multi_angle.json`

当前维度：

- 人的画像：会议参与、@我协作、群组、证据条数。
- 项目进展：主题/项目、状态、来源、相关人、证据。
- 任务闭环：待办、@我动作、下一步建议。
- 沟通压力：@我、置顶未读、告警群信号。
- 风险与数据质量：时间窗外数据、图片待办、空日志、缺失来源。

## 人的一天深度画像

`enrich-day` 会在已有 self run 的基础上，只读扩展拉取置顶群聊与协作人单聊上下文。默认建议限制在 1 天、少量群和少量人。

```bash
PYTHONPATH=src python3 -m dingmemo enrich-day --run-dir runs/<目录> --max-groups 5 --max-people 5 --group-limit 30 --direct-limit 30
PYTHONPATH=src python3 -m dingmemo day-portrait --run-dir runs/<目录>
```

输出：

- `reports/day_portrait.html`
- `reports/day_portrait.json`

分析角度：

- 注意力：置顶会话、未读、免打扰、群聊样本。
- 协作对象：会议参与、群聊发言、@我、单聊样本。
- 主题/项目：从群名、会议、消息、待办抽取主题。
- 任务：@我动作项、待办、需要确认事项。
- 风险：告警、阻塞、异常、需要确认、数据质量缺口。
- 总结：群聊总结、单聊总结、下一步建议。

## 项目实体、人员图谱与任务账本

为了对标市面上的个人助手 Agent，DingMemo 又补了三层结构化分析：

- `project-entities`：把会议、群聊、@我、待办、单聊合并成项目实体，输出状态、置信度、相关人、风险、动作、决策和证据。
- `person-graph`：把日程参会人、群聊发言人、@我触达人、通讯录候选人合并成人员节点，并生成协作边。
- `action-ledger`：把动作、风险、问题、决策抽成账本，为后续“确认后写回待办/日报/消息”做准备。

```bash
PYTHONPATH=src python3 -m dingmemo project-entities --run-dir runs/<目录>
PYTHONPATH=src python3 -m dingmemo person-graph --run-dir runs/<目录>
PYTHONPATH=src python3 -m dingmemo action-ledger --run-dir runs/<目录>
```

输出：

- `reports/project_entities.html`
- `reports/project_entities.json`
- `reports/person_graph.html`
- `reports/person_graph.json`
- `reports/action_ledger.html`
- `reports/action_ledger.json`

## 总控驾驶舱

`executive-dashboard` 会把一天画像、多角度画像、项目实体、人员图谱、任务账本、采集质量合并成一个 HTML 总控台，面向“早会前 brief / 项目复盘 / 管理视角 / 下一步自动化路线”。

```bash
PYTHONPATH=src python3 -m dingmemo executive-dashboard --run-dir runs/<目录> --query "我的一天多角度工作画像"
```

输出：

- `reports/executive_dashboard.html`
- `reports/executive_dashboard.json`


## 异构关系图与专业分析

`entity-network` 会把人、项目、组织、角色、会话、风险、任务放到同一张工作知识网络里，不再只是人员关系图。它输出枢纽节点、风险热点、结构社群和可视化 SVG。

`professional-analysis` 会基于异构关系图、任务风险账本和运行评测，生成更专业的结构判断：组织协作结构、风险传播、证据链完整度、责任闭环和管理 Playbook。

```bash
PYTHONPATH=src python3 -m dingmemo entity-network --run-dir runs/<目录>
PYTHONPATH=src python3 -m dingmemo professional-analysis --run-dir runs/<目录>
```

输出：

- `reports/entity_network.html`
- `reports/entity_network.json`
- `reports/professional_analysis.html`
- `reports/professional_analysis.json`

## 身份层、会议、搜索、执行队列与评测

这些模块把 DingMemo 从“分析报告”继续推进到“个人工作 OS”：

- `identity-layer`：合并通讯录、日程、群聊、单聊中的展示名和 userId，形成稳定身份层。
- `meeting-brief`：合并日程和 AI 听记，抽取参会人、摘要、动作、风险、决策。
- `index-run`：基于 SQLite FTS5 建本地搜索索引，支持关键词检索并返回证据来源。
- `execution-queue`：从任务风险账本生成 preview-only 执行草稿，遵循 preview-confirm-audit。
- `evaluate-run`：检查模块完整度、采集质量和展示成熟度。
- `long-memory`：跨多个 run 聚合项目记忆，观察项目是否跨天持续出现。

```bash
PYTHONPATH=src python3 -m dingmemo identity-layer --run-dir runs/<目录>
PYTHONPATH=src python3 -m dingmemo meeting-brief --run-dir runs/<目录>
PYTHONPATH=src python3 -m dingmemo index-run --run-dir runs/<目录> --query "BI Agent 风险" --limit 8
PYTHONPATH=src python3 -m dingmemo execution-queue --run-dir runs/<目录>
PYTHONPATH=src python3 -m dingmemo evaluate-run --run-dir runs/<目录>
PYTHONPATH=src python3 -m dingmemo long-memory --runs-root runs --out artifacts/memory
```

输出：

- `reports/identity_layer.html`
- `reports/meeting_brief.html`
- `reports/search_results.html`
- `reports/search_index.sqlite`
- `reports/execution_queue.html`
- `reports/run_evaluation.html`
- `artifacts/memory/long_memory.html`

### 一键生成完整展示建议

推荐直接用 `full-suite` 替代逐条命令。它会顺序生成项目实体、人员图谱、任务账本、身份层、会议 Brief、执行队列、搜索索引、总控台和运行评测，并重写总控台以保证内嵌评分与最终评测一致。

```bash
RUN=runs/<目录>
PYTHONPATH=src python3 -m dingmemo full-suite --run-dir "$RUN" --query "我的一天多角度工作画像" --search-query "BI Agent 风险" --search-limit 8
PYTHONPATH=src python3 -m dingmemo long-memory --runs-root runs --out artifacts/memory
```

如果需要调试单个模块，仍可单独运行上面的模块命令。

## 市场能力蓝图

`blueprint` 参考 Microsoft 365 Copilot、Gemini for Workspace、Slack AI、Notion AI、Glean、Motion/Reclaim、Granola/Fathom、Lindy 等个人/企业助手的能力模式，输出 DingMemo 的能力支柱和路线图。

```bash
PYTHONPATH=src python3 -m dingmemo blueprint --out artifacts/blueprint
```

输出：

- `artifacts/blueprint/assistant_blueprint.md`
- `artifacts/blueprint/assistant_blueprint.html`
- `artifacts/blueprint/assistant_blueprint.json`
