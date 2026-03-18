# A+ Image Agent 交接文档

本文档面向 `a_plus_ai_backend` 中 A+ 视觉策划（Stage2）与阶段3生图链路的维护者，重点覆盖：项目结构、关键数据流、当前进展、已知约束与可优化事项。

## 1. 一句话目标
- 输入：产品图（image_url）+ 卖点/品牌信息 + 目标比例/数量等参数
- 输出：A+ 视觉方案与绘图提示词（Stage2），并可进一步异步触发生图（Stage3）

## 2. 项目结构（按职责）
- 入口与路由
  - `main.py`：FastAPI app、HTTP 路由、统一校验/异常处理、内置联调 UI、WS 入口
  - `api/task.py`：任务 API（创建全流程任务、创建仅生图任务、查询任务）
- 业务服务（核心逻辑）
  - `services/agent_runner.py`：阶段1/阶段2 Agent 执行器（加载 prompt → 组装 messages → 调 LLM → 解析/归一输出）
  - `services/orchestrator.py`：任务编排（全流程任务/仅生图任务），维护 `TASK_POOL`，驱动 Stage3 生图
  - `services/image_generation_service.py`：阶段3生图（并发调第三方、重试、结果回写、WS 推送）
  - `services/llm_client.py`：OpenAI 兼容 LLM 客户端封装（读取环境变量，支持 base_url）
  - `services/prompt_loader.py`：从 `prompts/*.json` 加载并缓存 prompt 资产
- 数据模型（Pydantic Schema）
  - `models/marketing.py`：阶段1输入/输出结构（营销分析）
  - `models/stage2.py`：Stage2 输入/输出结构（`VisualPlanOutput`，每个 group 有 `drawing_prompt`）
  - `models/task.py`：任务与阶段3执行结构（`TaskExecution`、`GenerateOnlyTaskRequest` 等）
- Prompt 资产
  - `prompts/`：各 agent prompt JSON（重点关注 A+ 与 Secondary 的 prompt 文件）

## 3. 核心数据流（从“策划”到“生图”）
### 3.1 Stage2：生成绘图提示词（drawing_prompt）
两种调用方式：
- 单接口（分别跑某个 flow）
  - `POST /a-plus-image-agent`
  - `POST /secondary-image-agent`
- 聚合接口（推荐）
  - `POST /stage2/run`
  - 支持 `flows[]` + `payload_by_flow{flow: payload}`，并发执行多个 flow；单个 flow 失败不会阻断其它 flow

关键点：
- 入口会把 `marketing_analysis` 当作“字符串形式的 JSON”处理：先做 JSON 解析，再按 `MarketingAgentOutput` 结构校验与归一
- Stage2 的核心产物是 `groups[].drawing_prompt`，这是进入 Stage3 生图的直接输入

### 3.2 Stage3：异步生图（真正触发出图）
阶段3只存在“任务模式”入口（会创建 task_id 并异步执行）：
- `POST /generate-only`
  - 用 `prompts[]` 或 `plans[]` 直接创建“仅生图任务”
- `POST /generate-a-plus-task`
  - 创建“全流程任务”：阶段1（analyzing）→ 阶段2（planning）→ 阶段3（generating）
- 查询/订阅进度
  - `GET /task/{task_id}`：查询任务与每个 group 的出图状态/URL
  - `WS /ws/{task_id}`：实时推送任务状态与单图结果

## 4. 运行与联调入口
- 启动：`uvicorn main:app --host 127.0.0.1 --port 8000 --reload`
- 内置联调 UI：`GET /ui`
  - 支持：阶段1、阶段2（双 flow）、导出 Stage3 payload、仅生图任务、全流程任务 + WS 追踪

## 5. 当前进展（已完成）
- Stage2 多 flow 聚合并发：`/stage2/run` 使用并发执行，提升整体吞吐
- Stage2/Stage3 参数分层：
  - 与“视觉策划”强相关的参数（比例、品牌色、数量）在 Stage2 参与提示词构建
  - 与“出图执行”强相关的参数（output_format、resolution、max_concurrency 等）在 Stage3 执行层可按 flow 覆盖
- UI 支持双 flow 独立参数面板与“直接生图/任务模式”联动
- Stage3 生图并发与重试机制：
  - 以 group 为粒度并发执行（Semaphore 控制最大并发）
  - 每张图支持最多 2 次 attempt（失败会回写 error_message 并推送 WS）
- 第三方生图 Provider 支持 Kie，并支持“无 Key 时返回假 URL”的联调模式（便于前后端/任务链路验证）

## 6. 已知约束与风险点（维护者必读）
- 任务池为纯内存 `TASK_POOL`
  - 服务重启后任务会丢失；没有持久化与回收策略
- 计数与上限不一致
  - 阶段1/部分请求模型允许更大 count，但 Stage2/任务编排会对 count 做更严格的上限约束（需要统一策略）
- WS 连接管理为单连接映射
  - 同一个 task_id 多次连接可能覆盖旧连接；不支持多订阅广播
- LLM 输出依赖严格 JSON
  - 典型失败：输出 JSON 字段缺失/空串/结构不符导致校验失败

## 7. 未完成或可优化事项（按优先级）
- P0：阶段2可观测性（用户体验）
  - `/stage2/run` 增加 SSE/WS 进度，或至少返回每个 flow 的开始/完成/失败时间与错误分类
- P0：LLM 输出稳定性
  - 增加“解析失败重试”策略（低温重试/强制 json_object/输出修复器）
  - 对关键字段做更强的非空校验与兜底默认值策略
- P1：统一 count / 约束策略
  - 统一阶段1/阶段2/任务编排/前端 UI 的 count 上限与截断规则，并在响应里显式返回最终生效值
- P1：任务系统增强
  - 任务持久化（sqlite/redis/文件）、任务回收策略（TTL）、支持断线重连/多订阅
- P2：Prompt 资产治理
  - prompt 文件版本化与回归样例集（固定输入 → 期望输出结构），避免“改 prompt 引入结构不稳定”
- P2：安全与配置治理
  - `.env` 只放本地，提供 `.env.example`；禁止在日志/文档中输出 key；密钥泄露需立即轮换

## 8. 排障指引（值班/线上应急）
- 先确认入口与模式
  - “只想出图”：走 `POST /generate-only`
  - “全流程+出图”：走 `POST /generate-a-plus-task`
- 常见故障定位顺序
  1. 环境变量：LLM Key/Base URL、生图 Provider Key/URL 是否可用（不要把真实 key 写进文档或日志）
  2. Prompt 资产：`prompts/*.json` 是否可解析、是否被误改
  3. 输入 JSON：`marketing_analysis` 是否为合法 JSON 字符串且结构符合 `MarketingAgentOutput`
  4. 任务执行：`GET /task/{task_id}` 看 groups 状态与 error_message；必要时看 WS 推送

## 9. 维护建议（上手顺序）
- 优先理解“入口 → schema → runner → orchestrator → image_generation_service”这条链路
- 首次改动建议从 UI 里复现（`/ui`），确认最小闭环：阶段2产出 prompts → generate-only 出图
