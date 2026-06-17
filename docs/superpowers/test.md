# DingMemo 测试证据

## 覆盖范围

- 单元测试：安全策略、dws 命令包装、能力矩阵、采集计划、归一化、分析、报告、自检模块。
- CLI 契约：`doctor`、`capability-matrix`、`demo`、`smoke`、三种 `collect` dry plan。
- dws 集成：验证本机登录与 schema；小范围 self live 采集用于确认真实 dws 链路。

## 未覆盖风险

- 未做大规模历史消息分页采集，避免一次性读取过多真实数据。
- 未自动展开文档正文、邮件正文、会议纪要详情和附件内容。
- 未启用任何写动作，包括发消息、创建待办、写文档、处理审批。
- person 模式还未实现“姓名 -> userId -> 精确多源查询”的完整身份解析闭环。
- 项目知识图谱、向量检索、Web UI、权限治理仍是后续能力。

## 验收命令

```bash
python3 -m pytest -q
python3 -m compileall -q src
PYTHONPATH=src python3 -m dingmemo doctor
PYTHONPATH=src python3 -m dingmemo capability-matrix --out artifacts/capabilities
PYTHONPATH=src python3 -m dingmemo demo --out runs/demo
PYTHONPATH=src python3 -m dingmemo smoke --out artifacts/smoke
PYTHONPATH=src python3 -m dingmemo collect --mode self --days 1 --limit 2 --out runs --live
PYTHONPATH=src python3 -m dingmemo analyze --run-dir <live-run-dir> --query self-live-smoke
```

## 本轮优化覆盖

- `tests/test_graph.py` 覆盖 MemoryEvent 到知识图谱的节点/边构建与 Markdown 渲染。
- `tests/test_inspector.py` 覆盖运行质量检查、错误工件排除、空结果识别、来源覆盖率和补采建议。
- `tests/test_smoke.py` 已把知识图谱和运行质检纳入一键自检。

新增验收命令：

```bash
PYTHONPATH=src python3 -m dingmemo inspect-run --run-dir runs/<生成的目录>
```

## 多角度画像覆盖

- `tests/test_multi_angle.py` 覆盖人的画像、项目进展、多维度信息、HTML 渲染和听记时间窗过滤。
- 验证命令：`PYTHONPATH=src python3 -m dingmemo multi-angle --run-dir runs/<目录> --query "我的一天多角度工作画像"`。

## 人的一天深度画像覆盖

- `tests/test_enrichment_day_portrait.py` 覆盖置顶群聊拉取计划、协作人单聊拉取计划、enriched artifact 写入、Day Portrait 摘要和 HTML 渲染。
- 真实验证 run：`runs/20260612-233632-self-self`，扩展 5 个置顶群、5 个协作人，生成 58 条消息样本画像。

## 2026-06-13 验证记录

新增模块验证：

```bash
PYTHONPATH=src python3 -m pytest -q
PYTHONPATH=src python3 -m compileall -q src
```

结果：

- `51 passed in 0.13s`
- `compileall` 通过
- 新增 HTML 结构校验通过：identity_layer、meeting_brief、execution_queue、search_results、run_evaluation、executive_dashboard、long_memory。

真实样例 run `/Users/fangjie/Documents/dws/runs/20260612-233632-self-self`：

- `identity_layer.json`: total 20, resolved_with_user_id 5, unresolved_display_names 15
- `search_results.json`: documents 73, results 8
- `execution_queue.json`: items 19
- `run_evaluation.json`: score 96
- `artifacts/memory/long_memory.json`: projects 8

## 2026-06-13 Work OS 验收记录

本轮验证对象：

- `runs/20260613-104926-self-self` 当前结果集。
- `app/workos.html` 软件入口与 `/api/*` 本地服务。
- 老板驾驶舱、员工工作台、全面助手、结论叙事、可执行工作包、汇报报告、成熟项目操作系统等核心 HTML。

验收命令：

```bash
RUN=runs/20260613-104926-self-self
PYTHONPATH=src python3 -m dingmemo maturity-operating-system --run-dir "$RUN"
PYTHONPATH=src python3 -m dingmemo comprehensive-assistant --run-dir "$RUN"
PYTHONPATH=src python3 -m dingmemo employee-workbench --run-dir "$RUN"
PYTHONPATH=src python3 -m dingmemo boss-workbench --run-dir "$RUN"
PYTHONPATH=src python3 -m dingmemo narrative-summary --run-dir "$RUN"
PYTHONPATH=src python3 -m dingmemo actionable-workpack --run-dir "$RUN"
PYTHONPATH=src python3 -m dingmemo briefing-report --run-dir "$RUN"
PYTHONPATH=src python3 -m dingmemo system-console --run-dir "$RUN"
PYTHONPATH=src python3 -m dingmemo app-build --active-run "$RUN" --out app
PYTHONPATH=src python3 -m pytest -q
PYTHONPATH=src python3 -m compileall -q src
node --check /tmp/dingmemo_app.js
curl --max-time 3 http://127.0.0.1:8766/api/health
POST /api/jobs/start action=regenerate run_dir=runs/20260613-104926-self-self
```

结果：

- `91 passed in 0.29s`
- `compileall` 通过
- `app/workos.html` JS 语法检查通过
- 内容验收扫描通过：弱信号、闲聊短句、`mediaId`、`fileId:` 未进入用户可见核心页面
- 浏览器验收通过：Work OS 页面可打开，存在“选择运行”“启动分析”、1/3/7/14/30 天按钮、结果中心、11 个可打开结果入口，控制台无 error
- 本地服务 `/api/health` 返回 `service=ok`，`dws=configured`
- 任务接口验收通过：`/api/jobs/start` 以 regenerate 模式生成 job `1b96e65c05ec`，状态从 `running` 到 `completed`，并刷新 `app/workos.html`

## 2026-06-13 Work OS 产品化重构验收

本轮优化：

- 新增 `workos_core` 统一工作对象层：`EvidenceRecord`、`EntityRecord`、`InsightRecord`、`ActionRecord`、`WorkOSWorkspace`。
- `app/workos.html` 从报告门户升级为 8 个工作区：今日、项目、人员、证据、行动、汇报、运行记录、任务队列、设置。
- 首页保留“选择运行 / 启动分析”，同时展示项目、人员、行动、证据、质量评分等可操作指标。
- 项目、人员、证据、行动均支持详情抽屉；报告被降级为“导出产物”，不再是主操作界面。

验收命令：

```bash
PYTHONPATH=src python3 -m pytest -q
PYTHONPATH=src python3 -m compileall -q src
PYTHONPATH=src python3 -m dingmemo app-build --active-run runs/20260613-104926-self-self --out app
node --check /tmp/dingmemo_app.js
```

结果：

- `93 passed in 0.31s`
- `compileall` 通过
- `node --check` 通过
- 内容安全扫描通过：核心 Work OS 页面未出现 `mediaId`、`fileId:`、闲聊弱信号和套话型占位文案
- 当前 `app/app_state.json` 工作对象统计：项目 35、人员 51、证据 195、行动 73、结论 14、汇报 6、质量评分 86
- 浏览器验收通过：`今日工作台`、`项目作战室`、`人员协作图谱`、`证据中心`、`行动中心`、`汇报生成器` 可见；项目导航和项目详情按钮可用；控制台无 error

## 2026-06-13 专业软件化状态闭环验收

本轮优化：

- 新增 `workos_store` SQLite 状态层，路径为 `artifacts/workos_state.sqlite`。
- 新增 `/api/actions/update`，支持本地持久化行动状态和备注。
- 行动中心支持直接标记：`待确认`、`进行中`、`已关闭`、`备注`。
- 页面启动后会主动同步 `/api/app`，避免静态 `app_state.json` 落后于服务端状态。

验收命令：

```bash
PYTHONPATH=src python3 -m pytest -q
PYTHONPATH=src python3 -m compileall -q src
PYTHONPATH=src python3 -m dingmemo app-build --active-run runs/20260613-104926-self-self --out app
node --check /tmp/dingmemo_app.js
curl -X POST http://127.0.0.1:8766/api/actions/update \
  -H 'Content-Type: application/json' \
  -d '{"run_dir":"runs/20260613-104926-self-self","action_id":"act-1","status":"进行中","note":"API验收：已进入跟进"}'
```

结果：

- `97 passed in 0.32s`
- SQLite 校验通过：`act-1` 状态为 `进行中`，备注为 `API验收：已进入跟进`
- 浏览器验收通过：行动中心显示 73 条行动，状态按钮可见，持久化备注刷新后可见，控制台无 error

## 2026-06-13 DWS 能力实验室验收

本轮优化：

- 使用真实 `dws schema --format json` 扫描当前账号/企业可用能力。
- 新增 `dws_capability_radar`，把 DWS 产品能力映射为能力域、读/写边界、Agent 场景和安全规则。
- 新增 CLI：`PYTHONPATH=src python3 -m dingmemo dws-radar --schema artifacts/dws_schema.json --out artifacts/dws_radar`。
- Work OS 左侧新增 `能力` 工作区，展示 DWS 能力实验室。

当前能力扫描结果：

- 产品/服务：24
- 工具：432
- 读能力：188
- 写能力：191
- 能力域：7
- Agent 场景：8

验收命令：

```bash
dws auth status --format json
dws schema --format json > artifacts/dws_schema.json
PYTHONPATH=src python3 -m dingmemo dws-radar --schema artifacts/dws_schema.json --out artifacts/dws_radar
PYTHONPATH=src python3 -m dingmemo app-build --active-run runs/20260613-104926-self-self --out app
PYTHONPATH=src python3 -m pytest -q
node --check /tmp/dingmemo_app.js
curl http://127.0.0.1:8766/artifacts/dws_radar/dws_capability_radar.html
```

结果：

- `100 passed in 0.31s`
- `app/workos.html` 包含 `DWS 能力实验室`、`Agent 场景`、`能力域`
- `artifacts/dws_radar/dws_capability_radar.html` 可通过 HTTP 打开
- dws 认证状态：authenticated/token_valid/refresh_token_valid 均为 true

本轮残余风险：

- `/api/jobs/start` 的真实 live 采集未在验收中点击执行，避免重复读取真实钉钉数据。
- 当前执行队列仍是 preview-only 草稿，还不是带审批、发送、完成回流的状态机。
- EvidenceRecord / EntityRegistry / ActionDraft 已作为成熟项目操作系统缺口呈现，但尚未完全固化为强类型核心契约。

## 2026-06-13 个人助手层次化工作台验收

本轮优化：

- 将 `今日工作台` 从报告集合重构为个人助手指挥台：判断 -> 项目 -> 人 -> 行动 -> 证据。
- 新增首屏任务主张：`个人助手不是报表堆叠`、`今天先做什么`、`战情判断`。
- 新增 L1-L5 操作逻辑：`L1 判断`、`L2 项目`、`L3 人`、`L4 行动`、`L5 证据`。
- 新增 `主线推进`、`风险闭环`、`人和协作`、`下一步指令`、`证据链` 分区，避免用户进入页面后只看到明细列表。
- 修复窄视口下侧边栏占满首屏的问题，移动/内嵌浏览器视口改为横向导航。

验收命令：

```bash
PYTHONPATH=src python3 -m pytest -q
PYTHONPATH=src python3 -m compileall -q src
PYTHONPATH=src python3 -m dingmemo app-build --active-run runs/20260613-104926-self-self --out app
node --check /tmp/dingmemo_app.js
curl -I --max-time 2 http://127.0.0.1:8766/app/workos.html
```

结果：

- `101 passed in 0.31s`
- `app/workos.html` 包含 `个人助手不是报表堆叠`、`今天先做什么`、`战情判断`、`主线推进`、`人和协作`、`下一步指令`、`证据链`
- 浏览器验收通过：页面可渲染、控制台无 error、未出现 `undefined` / `NaN`
- 截图：`artifacts/workos-command-center.png`

## 2026-06-14 企业项目管理话术验收

本轮优化：

- 将 Work OS 导航从偏口号化/演示化话术调整为企业项目管理话术：`工作总览`、`项目管理`、`协作关系`、`数据依据`、`事项跟进`、`管理汇报`、`数据能力`、`分析记录`、`任务中心`、`系统设置`。
- 将主要模块标题替换为：`管理看板`、`个人工作台`、`综合分析`、`项目进展管理`、`事项中心`、`企业数据能力`。
- 主要报告页同步替换旧词：`老板驾驶舱`、`项目作战室`、`战情判断`、`下一步指令`、`DWS 能力实验室` 等不再出现在 Work OS 和主要结果 HTML 中。
- 保留内部接口名 `/api/actions/update` 不变，避免破坏已有状态持久化。

验收命令：

```bash
PYTHONPATH=src python3 -m pytest -q
PYTHONPATH=src python3 -m dingmemo app-build --active-run runs/20260613-104926-self-self --out app
node --check /tmp/dingmemo_app.js
curl --max-time 3 http://127.0.0.1:8766/app/workos.html
```

结果：

- `102 passed in 0.36s`
- `app/workos.html` 包含新标题：`工作总览`、`项目管理`、`协作关系`、`数据依据`、`事项跟进`、`管理汇报`、`事项中心`
- `app/workos.html` 未出现旧词：`老板驾驶舱`、`项目作战室`、`作战室`、`战情判断`、`下一步指令`、`人和协作`、`证据链`、`DWS 能力实验室`、`今日工作台`、`员工工作台`、`全面助手`、`行动中心`
- 本地服务已重启并监听：`127.0.0.1:8766`

## 2026-06-14 信息架构命名二次收敛验收

本轮优化：

- 将 `管理汇报` 调整为更通用、清晰的 `报告中心`，定位为集中查看分析报告、结论摘要、执行清单和导出结果。
- 将导航进一步收敛为企业系统常见栏目：`工作总览`、`项目进展`、`团队协作`、`依据中心`、`事项跟进`、`报告中心`、`系统能力`、`分析记录`、`任务中心`、`系统设置`。
- 将报告卡片统一为：`首页`、`系统能力`、`分析报告`、`项目治理`、`执行清单`、`结论摘要`、`管理看板`、`个人工作台`、`综合分析`、`数据审计`、`关系分析`、`写回队列`、`质量检查`。
- 同步更新 Work OS、系统能力页、项目治理页、分析报告页和能力报告页，避免主页面专业、点进去又出现旧名称。

验收命令：

```bash
PYTHONPATH=src python3 -m pytest -q
PYTHONPATH=src python3 -m dingmemo app-build --active-run runs/20260613-104926-self-self --out app
node --check /tmp/dingmemo_app.js
curl --max-time 3 http://127.0.0.1:8766/api/app
curl --max-time 3 http://127.0.0.1:8766/app/workos.html
```

结果：

- `102 passed in 0.34s`
- `api/app` 导航为：`工作总览`、`项目进展`、`团队协作`、`依据中心`、`事项跟进`、`报告中心`、`系统能力`、`分析记录`、`任务中心`、`系统设置`
- `api/app` 报告卡片为：`首页`、`系统能力`、`分析报告`、`项目治理`、`执行清单`、`结论摘要`、`管理看板`、`个人工作台`、`综合分析`、`数据审计`、`关系分析`、`写回队列`、`质量检查`
- Work OS 页面未出现旧名称：`管理汇报`、`数据能力`、`协作关系`、`数据依据`、`系统功能台`、`本次结果报告`、`成熟项目操作系统`、`可执行工作包`、`结论叙事`、`行动中心`
- 浏览器验证通过，控制台无 error

## 2026-06-14 企业软件壳层验收

本轮优化：

- 将 Work OS 从“报告查看器”继续收敛为企业软件工作台：工作总览只呈现判断、项目、人员、事项、依据和运行健康。
- 报告类页面只保留在 `报告中心`，作为分析结果归档，不再在首页和项目页穿插展示。
- 移除产品界面的开发态/静态页话术：`导出报告`、`报告是产物`、`系统出口`、`预览`、`JSON`、`iframe`、`HTML`。
- 设置页改为业务化表达：`连接状态`、`默认参数`、`接口与安全边界`，不再暴露 raw JSON 按钮。
- 写回策略表达从 `preview-only` 改为“先确认后写回”，保持默认只读和人工确认边界。

验收命令：

```bash
PYTHONPATH=src python3 -m pytest -q
PYTHONPATH=src python3 -m dingmemo app-build --active-run runs/20260613-104926-self-self --out app
node --check /tmp/dingmemo_app.js
curl --max-time 3 http://127.0.0.1:8766/api/app
curl --max-time 3 http://127.0.0.1:8766/app/workos.html
```

结果：

- `103 passed`
- `tests/test_software_app.py::test_workos_is_application_shell_not_report_viewer` 先失败后修复通过。
- `app/workos.html` 已重建，静态扫描未出现：`导出报告`、`报告是产物`、`系统出口`、`预览`、`JSON`、`<iframe`、`setPreview`、`HTML`。
- `node --check /tmp/dingmemo_app.js` 通过。
- 本地服务 `127.0.0.1:8766` 可访问，`/api/app` 返回当前 active run 和企业化导航。
