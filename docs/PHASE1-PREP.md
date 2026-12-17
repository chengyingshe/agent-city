# Phase 1 准备

> 基于 Phase 0 第二轮验收通过后的工作基线。Phase 1 只做准备，不改变 Phase 0 验收口径。

## 目标

- 扩展到 120+ agents 与 12 个场景，保留 5 分钟 tick、活动承诺期、容量和排队不变量。
- 启用 L1 分组 worker，按 household、school、company 分批在 tick 外生成计划，失败回退 L0。
- 为少量焦点居民接入 L2 对话接口，严格限制预算、超时和 schema。
- 建立事件流公开观察和涌现测试，使用 journal 重放计算传播链。

## 进入条件

- Phase 0 commit `088f64f` 的行为修复与 commit `cf224da` 的证据刷新已在 `main`。
- 第二轮 30 人 7 天活性证据满足 needs、停留、入口、hospital 和 queue 门槛。
- 120 人 p95、确定性、L1 降级、pytest 和前端构建继续作为回归门。

## 分步工作包

1. **场景与容量**
   - 将 Muse 提供的 12 场景 manifest 接入同一 schema。
   - 为每个 spot 补齐 queue_limit、wait_limit_ticks 和候选改道序列。
   - 增加 120/300 agents 的容量压力与 FIFO 排队重放测试。

2. **L1 批量认知**
   - 实现分组上下文和版本化 `next_plan` 注入。
   - 每日最多 6 个批次，provider 超时、非法计划和预算超限均写 `cognition_fallback`。
   - tick 只读取已提交的只读计划，禁止 provider 进入 tick 调用链。

3. **L2 焦点对话**
   - 只允许显式焦点居民进入 L2。
   - 保存 prompt 预算、延迟、失败原因和 fallback 事件，不把模型输出写入确定性核心轨迹。

4. **涌现验证**
   - 注入 `bar.opening.invite`，只给 3 名居民初始事件。
   - 通过 encounter/chat 记忆和 evidence_ids 重放传播深度、首次传播 tick、到场人数和来源链。
   - 测试至少两次独立对话传播和未收到邀请居民的来源完整性。

5. **前端观察**
   - 继续消费 FastAPI snapshot/events，增加批次状态、fallback、传播链和成本面板。
   - 保持资产状态 `待生图替换`，不在仓库加入 Muse 生成图片。

## Phase 1 证据目录

- `docs/evidence/phase1-120-determinism.*`
- `docs/evidence/phase1-l1-batches.*`
- `docs/evidence/phase1-l2-budget.*`
- `docs/evidence/phase1-emergence.*`
- `docs/evidence/phase1-performance.*`

每个工作包独立 commit 并推送到 `main`。任何未达标指标保留真实数字和后续计划。