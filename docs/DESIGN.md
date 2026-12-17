# Agent City 深度设计

> 版本：Phase 0 基线，2026-12-17
> 范围：30 个 human agent、6 个可观察场景、7 天确定性模拟。Muse 负责生图，本仓库只提供资产 manifest 与点位。

## 分歧与取舍

1. **本地运行优先于强制 Postgres**。任务书要求 FastAPI + Postgres 范式，但 Phase 0 验收必须在无密钥、无外部服务时完成。因此领域层定义持久化端口，默认使用内存 snapshot/event store，Postgres 适配器保留同一接口。这样不改变生产边界，也不让环境准备掩盖模拟正确性。
2. **Phase 0 不实现真实 LLM、L2 深模型和 12 场景**。保留 L1 worker、预算、计划校验和降级契约，默认关闭。认知结果只能在 tick 外生成，tick 只消费已版本化的只读 plan。
3. **医院访问采用可复现病患种子事件**。自然 needs 仍会触发就医，但为了让“六场景均有真实到访”成为稳定验收门，首日为两名居民注入确定性门诊需求。
4. **记忆 relevance 采用确定性词项匹配**。Phase 0 不依赖 embedding 或 pgvector，接口保留替换点。三因子权重沿用方案 v1 的起点 recency 0.5、relevance 3、importance 2，并登记为原理参考而非代码复用。
5. **家按 household spot 建模**。`home` 是 place 类型，30 个居民分到 10 个容量为 3 的 spot，避免无限容量掩盖排队语义。

## 1. 世界模型

### 1.1 层级与标识

所有空间数据由 `DomainPack` 提供，不写入 tick 特例。层级固定为 `district -> place -> zone -> spot`。

- `district` 是街区和路网分区，Phase 0 配置 residential、campus、commercial、medical 四个街区。
- `place` 是建筑，拥有类型、户外入口、可用时间和资产引用。首批 place 为 `home`、`school`、`company`、`gym`、`bar`、`hospital`。
- `zone` 是室内功能区，例如 classroom、office-floor、treadmill、counter、clinic。
- `spot` 是可占用点位，字段包括 `capacity`、`x/y`、`queue_limit`、`wait_limit_ticks`。spot 满员时进入稳定队列，超时按候选活动顺序改道。

地点引用只使用稳定 ID。前后端都读取同一份 `assets/scene-manifest.json`，不复制坐标。

### 1.2 时间与移动

`WorldClock` 的游戏粒度固定为 5 分钟，一个游戏日 288 tick。`clock.day`、`minute_of_day`、`phase` 是 snapshot 的一部分。暂停不推进逻辑时钟，10x 只是批量执行相同 tick，跳日先完成当前日的确定性夜间快进，再从次日 06:00 开始。

户外移动使用 world-harness 提供的路由接口，室内移动只在同一 place 的 spot 图上移动。每个移动状态有 `place_id`、`zone_id`、`spot_id`、`path`、`path_started_tick`。路径失败写 `route_failed` 事件，按确定性候选顺序选择同 place 其他 spot，全部失败才回家。

### 1.3 容量、排队与活性

队列按 `(requested_tick, agent_id)` 排序，队列和占用写入 snapshot。每个 spot 的等待上限为 6 tick。超时执行一次改道，改道目标优先同 zone、再同 place、最后是活动的 fallback place。连续两次失败进入 home，设置最短停留 12 tick，避免医院/回家振荡。

## 2. Human agent

### 2.1 领域记录

每个居民拥有稳定 `persona`、可变 `needs`、`currently`、`schedule`、`plan_version`、`memories`、`relations`。Phase 0 固定 30 份 fixture，覆盖学生、教师、工程师、销售、健身教练、酒吧员工、医生、护士、病患和自由职业者，作息覆盖早班、日班、晚班。

Needs 使用 0–100 浮点值，字段为 `energy`、`hunger`、`social`、`fun`、`money`、`health`。每 tick 先确定性衰减，再按活动恢复。阈值决策使用滞回，低于 25 触发恢复活动，高于 60 才解除，防止来回切换。

### 2.2 记忆流与证据链

统一记忆结构如下。

```json
{
  "id": "m-000123",
  "kind": "event|thought|chat",
  "agent_id": 7,
  "created_tick": 42,
  "accessed_tick": 80,
  "expire_tick": null,
  "content": "在 bar 与 12 号居民交谈",
  "poignancy": 0.0,
  "evidence_ids": ["e-000042"]
}
```

事件由 tick、稳定序号和类型生成 ID，禁止 UUID 和墙上时间进入轨迹 hash。写入事件时建立 `evidence_ids`，thought/chat 必须能追溯到事件或已有记忆。过期记忆不参与检索，但保留在 event journal 中供回放。

检索分数为 `0.5 * recency + 3 * relevance + 2 * importance`，recency 使用按 tick 的指数衰减，relevance 为 query token 与内容/标签的确定性重合度，importance 由 poignancy 归一化。每次命中更新 `accessed_tick`，排序以 score、created_tick、id 稳定打破平局。

关系是无向边，字段 `affinity`、`familiarity`、`last_interaction_tick`。只有 encounter/chat 事件可以改变权重，变化被限制在每次 ±0.05 内，并写明原因。

## 3. 认知架构

### 3.1 tick 内外边界

NPCHarness 的 `tick`、`_tick_locked`、`_commit_tick`、`advance_paths`、`reconcile_snapshot`、`get_snapshot`、`save_snapshot` 均由引擎最终实现，`HumanHarness` 不覆盖。tick 内只做读取 plan、needs 更新、活动推进、移动、容量处理、相遇事件、snapshot 与 journal 提交。

认知 worker 在 tick 外运行，读取某一 tick 的只读 snapshot，生成候选 plan 后通过 schema、地点存在性、时间窗口不重叠、版本号检查，再原子地注入 `next_plan`。worker 失败、超时或结果不合法时写 `cognition_fallback` 并保留 L0 plan。

### 3.2 计划与反思

计划分三层。

1. 日计划由职业模板生成，固定 12 个 2 小时窗口。
2. 时段分解把当前窗口拆成活动、地点和 spot 候选。
3. 即时修订只允许在下一个决策边界生效，且不能覆盖已经开始的活动。

反思阈值为最近未反思记忆 poignancy 累计达到 8。L0 只生成规则摘要，L1 可在夜间批量生成 thought。Phase 0 不等待模型，不把反思结果直接写入当前 tick。

感知半径为同一 spot 及相邻 spot，注意力带宽为每 tick 最多 4 个新事件，按距离、poignancy、稳定 ID 排序。相遇按 `place_id/spot_id/tick` 建索引，配对只在同点位生成，60 分钟冷却。双方反应使用 `decide_chat` 与 `decide_wait` 的确定性规则，达到终止条件后各写一条 chat 记忆并安排下一决策边界。

## 4. 30+ 分层调度与成本边界

- **L0 全员**。职业模板、needs 阈值、地点映射、队列和关系更新，零 LLM 成本，保证无 key 可运行。
- **L1 分组 worker**。按 household、school、company 分组，每日最多 6 个批次。接口使用 `CognitionProvider.generate_plans(context)`，默认 `enabled=false`。每批次有超时、预算和 schema 校验，失败降级 L0。
- **L2**。Phase 0 禁用，保留未来焦点居民和深度对话的接口，不建立网络调用路径。

预算配置写入 `.env.example`，包括 `CITY_LLM_ENABLED=0`、每日批次上限、超时和最大 token。没有密钥时不导入 HTTP 客户端。任何网络调用只能发生在 worker 进程，tick 代码路径无 provider 引用。

错峰由 persona 的 `decision_minutes` 和 agent_id 派生。相遇索引按 place/spot 分桶，避免全城两两扫描。120 人压力探针作为 Phase 0 性能门，300 人只作为附加数据，不作为交付前置条件。

## 5. world-harness 接口与引擎缺口

依赖 `world-harness==1.1.0`。本地开发使用公开仓 wheel 或等价源码路径，Phase 0 默认从 `vendor/world_harness` 加载，wheel SHA-256 为参考项目登记的 `c066998e…089f7d`。city 不修改引擎源码。

复用接口包括 `NPCHarness`、`DomainPack`、`ActivityDef`、`RngService`、`MemorySnapshotStore`、`MemoryEventBus`、`TickEngine`、`AsyncioLock` 和 `MemoryEntry`。固定操作由引擎保护，领域通过活动、人格、needs、相遇和经济 hook 接入。

逐项验证结果写入 `docs/ENGINE-GAPS.md`，每项必须标记为“已有可复用”“已验证缺失”或“待验证”，附最小复现与通用化测试想法。候选缺口为层级场所、班次日程、长期关系/记忆 hook、版本化认知计划、空间索引、snapshot 增量、资产 manifest 校验和多尺度时间。若缺口确认存在，city 只记录适配边界，不复制引擎内部实现。

## 6. 场景资产管线

Muse 生产 12 场景的空场景图，Phase 0 只登记 6 个 manifest 项。manifest schema 如下。

```json
{
  "scene_id": "bar",
  "status": "待生图替换",
  "asset": {"provider": "muse", "model": "gpt-image-2", "path": null},
  "canvas": {"width": 1600, "height": 900, "origin": "top-left"},
  "spots": [{"id": "bar.counter", "zone": "counter", "x": 0.50, "y": 0.58, "capacity": 4}]
}
```

坐标采用 0–1 归一化 top-left 原点，前端渲染统一乘以 canvas 尺寸。资产状态为 `待生图替换` 时只显示 CSS/SVG 场景和明显标记，禁止将占位图当成成品。昼夜用 CSS 罩层，暂不生产昼夜变体。avatar 是程序化 SVG，位置只来自 spot 坐标。

## 7. 开放式演进与阶段验收

- **Phase 0**：30 人、6 场景、L0 闭环、L1 接口、7 天模拟、前端可观察、确定性和性能证据。
- **Phase 1**：120+ 人、12 场景、L1 批量和 L2 焦点对话、事件流公开观察、成本门与涌现测试。
- **Phase 2**：用户以 human 入城，居民形成用户记忆并可被事件影响。
- **Phase 3**：MCP/API 外部 agent 入驻、自建场所、读写分权和 tick 序列化。
- **Phase 4**：多城、季节、长期职业与关系演化。

每阶段必须保留轨迹 hash、性能报告、失败降级统计和引擎缺口状态，不能以视觉资产完成替代行为验收。

## 8. 涌现验证设计

Phase 1 注入 `bar.opening.invite`，只给 3 个居民写入事件。测量事件在 encounter/chat 记忆中的传播深度、首次传播 tick、最终到场人数和未收到邀请居民的来源链。判据为至少 2 次独立对话传播、来源链完整、最终到场比例达到预设阈值，所有指标从 journal 重放计算。Phase 0 只提供事件 schema 和测量脚本接口，不把涌现判据伪装成当前交付。

## 9. 技术栈与仓库结构

```text
agent-city/
  backend/
    pyproject.toml
    city/
      domain.py          # DomainPack、层级场所、manifest 校验
      humans.py          # fixtures、HumanHarness、L0 hooks
      cognition.py       # L1 provider、校验、降级
      simulation.py      # 无头 runner、报告和轨迹 hash
      storage.py         # snapshot/event 端口与内存实现
    tests/
  frontend/
    package.json
    src/
  assets/scene-manifest.json
  scripts/run_simulation.py
  docs/DESIGN.md
  docs/ENGINE-GAPS.md
  docs/evidence/
  .env.example
```

FastAPI 通过 storage 端口读取 snapshot、事件和居民详情，Postgres 适配器在 Phase 0 后接入。Vite SPA 消费相同 JSON schema。`uv run --python 3.13` 可创建本地环境，`pytest`、`npm run build` 和模拟脚本均不需要真实 LLM key。

## 10. 验收证据口径

1. **确定性**：同 seed、同配置运行两次，规范化 journal 与轨迹 hash 必须一致，报告保留两条命令和原始输出。
2. **性能**：分别报告 30 人 tick 与 120 人压力探针的样本数、p50、p95、p99。目标为 120 人 p95 ≤ 0.15 秒，超标写真实数字和瓶颈。
3. **活性**：7×288 tick 无卡死，6 个 place 均有非零到访，needs 分布不集体低于下限，连续无进展 agent 数为 0。
4. **降级**：`CITY_LLM_ENABLED=0` 跑完整城市；强制 L1 失败仍提交 tick、写 fallback 事件，轨迹可重复。
5. **测试与构建**：pytest 全绿，前端 build 成功，manifest 坐标校验通过。
6. **红线**：扫描确认 tick 固定操作未被覆盖、tick 路径无 LLM 调用、无远程推送、无部署、无密钥、无生图文件。

所有证据写入 `docs/evidence/`，包含命令、时间、commit、配置、原始 stdout/stderr 和结论。未达标项必须标注实际结果、影响和后续计划。

## 11. 参考登记

GenerativeAgentsCN 仅作为记忆流、三因子检索、反思、分层计划、感知带宽、社交冷却和回放思想的原理参考。Phase 0 不复制其代码、提示词或数据文件。若后续复用 Apache-2.0 片段，新增 NOTICE、来源 commit 和对应文件清单。
