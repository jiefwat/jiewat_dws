# DingMemo 钉钉工作记忆 Agent 设计

## 目标

从 0-1 构建一个本地优先的个人助手服务，最大化利用本机 `dws` 钉钉能力，把“我自己、指定员工、指定项目”在钉钉中的可访问留痕汇聚为可检索、可审计、可复盘的工作记忆，并输出项目进展、人员画像、风险清单、待办建议和管理简报。

## 关键边界

- **权限边界**：只读取当前 `dws` 登录账号在企业策略下可访问的数据；不绕过钉钉权限，不使用 curl/OpenAPI/浏览器替代 `dws`。
- **安全边界**：第一版默认 read-only。发送消息、创建待办、修改文档、删除权限等写动作只进入计划建议，不自动执行。
- **隐私边界**：采集按目标、关键词、时间窗、数量上限执行；原始数据保存在本地 `runs/`，分析报告默认脱敏展示 userId、手机号、邮箱等敏感字段。
- **审计边界**：每次 `dws` 调用记录命令、时间、目标、退出码、输出文件和错误摘要，方便追溯。

## 产品形态

DingMemo 同时支持三种视角：

1. **个人助手视角**：汇总我的日程、待办、审批、日志、@我消息、置顶会话、会议纪要，生成今日工作台、周复盘、未闭环事项。
2. **员工画像视角**：输入姓名/手机号/userId 后，通过通讯录、共同群、消息、文档、日志、日程、审批、考勤摘要等可访问线索，还原协作网络、项目参与度、产出、风险与支持建议。
3. **项目驾驶舱视角**：输入项目关键词后，跨群聊、文档、知识库、会议纪要、日程、待办、审批、邮件和日志还原时间线、负责人、阶段成果、阻塞项和下一步建议。

## dws 能力映射

| 域 | dws 产品 | 第一版用途 |
| --- | --- | --- |
| 组织与人员 | `contact`, `aisearch` | 当前用户、人员搜索、组织关系、共同群线索 |
| 消息沟通 | `chat`, `im` | 关键词消息、单聊/群聊、@我、置顶/未读会话 |
| 文档知识 | `doc`, `wiki`, `drive`, `sheet`, `aitable` | 文档搜索、文档内容、知识库、表格/多维表线索 |
| 会议协作 | `calendar`, `minutes`, `live` | 日程、参会人、会议纪要、转写摘要 |
| 工作流 | `todo`, `oa`, `report`, `attendance` | 待办、审批、日报周报、考勤摘要 |
| 对外沟通 | `mail`, `ding` | 邮件搜索、DING 状态；写动作只做建议 |
| 平台辅助 | `schema`, `doctor`, `auth`, `recovery` | 能力发现、健康检查、错误恢复指引 |

## 架构

```mermaid
flowchart TD
    CLI[CLI / Local Service] --> Policy[Read-only Safety Policy]
    Policy --> DwsClient[dws subprocess client]
    DwsClient --> DWS[(DingTalk via dws)]
    DwsClient --> Audit[Audit Log]
    DwsClient --> Raw[Raw JSON Artifacts]
    Raw --> Normalize[Normalizer]
    Normalize --> Events[Work Memory Events]
    Events --> Analyzer[Project / Person / Self Analyzer]
    Analyzer --> Reports[Markdown + JSON + HTML Reports]
    Analyzer --> Suggestions[Action Suggestions, no auto-write]
```

### 模块职责

- `DwsClient`：统一执行 `dws ... --format json`，解析 JSON，处理错误，写审计。
- `SafetyPolicy`：阻断写/删/发送/撤回/权限变更命令，除非未来显式开启 mutation 模式。
- `CapabilityRegistry`：从 `dws schema` 生成能力矩阵，识别当前企业实际可用工具。
- `Collectors`：按目标视角编排只读数据采集，所有采集都有时间窗和 limit。
- `Normalizer`：把不同产品输出转成统一 `MemoryEvent`。
- `Analyzer`：基于事件做关键词、人员、时间线、风险、待办、文档证据聚合。
- `Reporter`：输出本地 Markdown / JSON / HTML，可后续接入 Web UI。

## 数据模型

核心事件 `MemoryEvent` 字段：

- `source`：`chat` / `doc` / `calendar` / `minutes` / `todo` / `oa` / `report` / `mail` / `contact` 等。
- `title`：事件标题或摘要。
- `text`：可检索正文片段。
- `time`：事件时间，保留原始字段。
- `actors`：参与人、发送人、创建人、审批人等。
- `links`：文档、会话、审批、邮件等可回跳链接。
- `raw_ref`：原始 JSON 文件路径。
- `sensitivity`：`normal` / `personal` / `restricted`。

## 第一版交付范围

- Python 本地工程，支持 `python -m dingmemo ...`。
- `doctor`：验证 dws 登录、版本、schema、服务发现。
- `capability-matrix`：生成当前企业可用能力矩阵。
- `collect`：支持 `self`、`person`、`project` 三种模式的只读采集计划和可选 live 执行。
- `analyze`：把采集结果转为工作记忆事件并生成报告。
- `demo`：不访问真实钉钉数据，用 fixtures 生成一份示例项目驾驶舱。
- 测试覆盖安全策略、dws 命令构造、能力矩阵、归一化、报告生成。

## 后续演进

1. 增加本地 Web UI：个人工作台、项目驾驶舱、员工画像、证据溯源。
2. 增加本地向量索引：跨消息/文档/纪要问答。
3. 增加可控执行 Agent：根据报告创建待办、发 DING、写日报、生成钉钉文档，但每次写操作都要预览并确认。
4. 增加组织级治理：角色权限、脱敏策略、留痕保留周期、审计导出。
