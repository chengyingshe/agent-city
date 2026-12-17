# world-harness v1.1.0 引擎缺口验证矩阵

> 依据：任务书与 `docs/DESIGN.md` 的 Phase 0 约束，核对 `backend/vendor/world_harness` 中的 v1.1.0 源码。
> 状态只使用三种值：**已有可复用**、**已验证缺失**、**待验证**。
>
> 结论范围限定在公开接口和当前 vendor 源码。未把 city 侧尚未实现的适配器误记为引擎能力。所有复现均应在仓库根目录执行，并先设置 `PYTHONPATH=backend/vendor`。

## 总览

| 能力项 | 状态 | 可复用入口 | 结论 |
| --- | --- | --- | --- |
| 层级场所（district → place → zone → spot） | 已验证缺失 | `host.domain.load_domain_pack`、`grid.WorldGrid` | DomainPack 只校验 `map.width/height/places` 为对象，WorldGrid 只处理 tile、address 和 object，未定义四级层级、spot 容量或排队语义。 |
| 班次日程与 12 个时段计划 | 已验证缺失 | `ActivityDef.duration`、`cognition.planner.validate_plan` | 有活动时长和固定 12 槽计划校验，但没有职业班次、跨日排班、当前时段占用或日程生成器。 |
| 长期关系与记忆 Hook | 待验证 | `social.Relationship`、`MemoryStore`、`NPCHarness.on_encounter` | 已提供关系数据结构、记忆存储协议和相遇 Hook；长期记忆证据链、访问时间、过期策略、关系 familiarity 与持久化组合需要宿主验证。 |
| 版本化认知计划 | 待验证 | `planner.validate_plan`、`NPCHarness.cognition`、`reconcile_snapshot` | 计划窗口、活动/地址/好友字段校验已有；没有 plan version、snapshot version 比对及原子注入接口，需验证宿主是否补齐并处理过期计划。 |
| 空间索引与相遇查询 | 已有可复用 | `grid.WorldGrid`、`social.pairs`、`social.nearby` | 已有 A*、地址到 tile、可达性、邻近距离和稳定排序的基础；同 spot 感知半径、相遇冷却和按 spot 分桶由宿主组合。 |
| snapshot 增量与并发一致性 | 待验证 | `MemorySnapshotStore`、`RedisSnapshotStore`、`RedisPostgresSnapshotStore`、`TickEngine` | 有全量 snapshot、tombstone 过滤、DB-first/cache-second 和 tick 锁；没有增量 patch、冲突版本令牌或恢复演练，需在目标存储上验证。 |
| 资产 manifest 校验 | 已验证缺失 | `host.domain.load_domain_pack` | DomainPack 校验地图和经济配置，不读取 `scene-manifest.json`，也不校验 scene/zone/spot 引用、坐标范围和资产状态。 |
| 多尺度时间（5 分钟 tick、10x、跳日） | 已验证缺失 | `clock.WorldClock`、`tick.window_status`、`examples.schedule_movement` | WorldClock 按真实 epoch 计算时间，`window_status` 只判断单个窗口；没有固定 5 分钟 tick、10x 批量等价、跳日夜间快进或暂停语义。 |

## 逐项证据、最小复现与通用化测试

### 1. 层级场所

**状态：已验证缺失。** `DomainPack` 协议只要求 `activities()`（`harness.py:14-16`）。`load_domain_pack` 只检查 `map.places` 是对象（`host/domain.py:39-44`），不会递归验证 district、place、zone、spot。`WorldGrid` 的地址接口返回 tile 列表（`grid.py:102-107`），没有容量和队列字段。

最小复现：

```python
from world_harness.host.domain import load_domain_pack

pack = {
    "map": {"width": 4, "height": 4, "places": {"broken": {"anything": 1}}},
    "activities": ["idle"], "values": {},
    "economy": {"items": {}, "recipes": {}}, "copy": {},
}
load_domain_pack(pack)  # 通过；不会发现缺少 district/zone/spot/capacity
```

通用化测试想法：构造完整四级 fixture，断开每一层引用、设置非正容量、超出地图坐标和超过 `queue_limit`，断言 schema 在具体路径失败；再验证满员后 FIFO（`requested_tick, agent_id`）和超时改道的结果序列。

### 2. 班次日程与时段计划

**状态：已验证缺失。** `ActivityDef` 只有 `duration`、`preconditions` 和完成回调（`activity.py:6-14`）。`validate_plan` 固定校验 12 个参考窗口及活动合法性（`cognition/planner.py:12-37`），不表达职业班次、跨日窗口或已经开始的活动不可覆盖。

最小复现：

```python
from world_harness.cognition.planner import validate_plan

reference = [{"start": i * 120, "end": i * 120 + 120} for i in range(12)]
plan = [{**slot, "activity": "work", "label": "shift"} for slot in reference]
validate_plan(plan, reference=reference, activities={"work"})  # 通过；无班次来源或职业约束
```

通用化测试想法：为早班、晚班、跨午夜班次生成日程，断言窗口不重叠、班次外不可安排工作、已开始活动不被即时计划覆盖，并用同一 seed 比较 10x 与逐 tick 执行的计划边界。

### 3. 长期关系与记忆 Hook

**状态：待验证。** `Relationship` 仅包含 `a`、`b`、`affinity` 和 `last_interaction`（`social.py:7-13`）。`MemoryStore` 只声明 append、recall、summarize_day（`memory.py:15-19`），`InMemoryStore` 按条数保留记录（`memory.py:21-36`）。`NPCHarness.on_encounter` 是可覆盖的空 Hook（`harness.py:178-179`）。这些接口可复用，但没有保证 DESIGN 要求的 `evidence_ids`、`accessed_tick`、`expire_tick`、familiarity、持久化和回放闭环。

最小复现：

```python
from datetime import date
from world_harness.memory import InMemoryStore, MemoryEntry

store = InMemoryStore(retention=1)
awaitable = store.append(1, MemoryEntry(date.today(), "encounter", 1.0))
# MemoryEntry 没有 created_tick/accessed_tick/evidence_ids；retention 只按条数截断
```

通用化测试想法：注入 encounter、chat、thought 三类事件，断言每条记忆可回溯事件 ID；重复 recall 更新 accessed_tick；过期记忆不参与检索但仍在 journal；关系变化单次不超过 ±0.05，重放后 affinity 与首次运行一致。

### 4. 版本化认知计划

**状态：待验证。** `Planner.generate` 在 tick 外生成计划，并调用 `validate_plan` 清理模型字段（`cognition/planner.py:47-61`）。`NPCHarness` 接收可选 `cognition`（`harness.py:70-83`），`reconcile_snapshot` 交给宿主适配器（`harness.py:120-127`）。源码没有计划版本字段、读取时 snapshot 版本检查、原子 `next_plan` 注入或过期计划拒绝。

最小复现：

```python
from world_harness.cognition.planner import validate_plan
# 同一份合法 plan 没有 version/snapshot_version 字段，无法区分旧计划和当前计划
clean = validate_plan(plan, reference=reference, activities={"work"})
assert "version" not in clean[0]
```

通用化测试想法：并发提交同一 agent 的 v1/v2 计划，注入一个已过期 snapshot，断言只接受期望版本且提交原子；provider 超时、非法地址、非法窗口都应写 `cognition_fallback` 并保留 L0 计划。

### 5. 空间索引与相遇查询

**状态：已有可复用。** `WorldGrid.find_path` 提供四方向 A*（`grid.py:125-139`），`tiles_of_address` 和 `interact_tiles` 提供地址/对象索引（`grid.py:102-107`），`nearby` 提供距离判断、`pairs` 对 ID 稳定排序后生成组合（`social.py:15-20`）。这些是路径和邻近查询基础，但相遇语义仍由 city 组合。

最小复现：

```python
from world_harness.social import pairs, nearby
assert list(pairs([3, 1, 2])) == [(1, 2), (1, 3), (2, 3)]
assert nearby((0, 0), (3, 4), 5)
```

通用化测试想法：对随机可行地图验证路径只走可行 tile、目标可达时最终到达；对同一 spot 的居民按 agent ID 稳定配对；增加 60 分钟冷却和按 `place_id/spot_id/tick` 分桶的基准，确认不退化为全城两两扫描。

### 6. snapshot 增量与并发一致性

**状态：待验证。** `MemorySnapshotStore` 只保存 JSON 全量快照并应用 tombstone（`snapshot.py:90-100`）。Redis 实现通过 Lua 过滤 tombstone（`snapshot.py:13-45`），DB-first 适配器先失效缓存、提交数据库再写缓存（`snapshot.py:102-124`）。`TickEngine` 可串行化单 event loop 或 Redis 锁（`tick.py:24-59`）。没有增量 patch、版本号冲突检测或故障恢复测试。

最小复现：

```python
from world_harness.snapshot import MemorySnapshotStore
store = MemorySnapshotStore()
await store.save({"1": {"needs": {"energy": 80}}})
await store.save({"1": {"needs": {"hunger": 20}}})
# 第二次 save 是替换全量 JSON，不是字段级增量合并
```

通用化测试想法：并发 tick、删除 agent 与旧 snapshot save 交错执行，断言 tombstone 永不复活；模拟 DB 提交成功而缓存写入失败，重启读取必须回源；对 patch 合并、版本冲突和全量/增量恢复分别做属性测试。

### 7. 资产 manifest 校验

**状态：已验证缺失。** `load_domain_pack` 的 schema 只有 `map`、`activities`、`values`、`economy`、`copy`（`host/domain.py:29-60`），没有 manifest 文件入口或资产字段约束。`types.py` 的 `Snapshot` 只是 `dict[str, Any]`（`types.py:9-11`）。

最小复现：

```python
from world_harness.host.domain import load_domain_pack
pack = {"map": {"width": 1, "height": 1, "places": {}},
        "activities": ["idle"], "values": {},
        "economy": {"items": {}, "recipes": {}}, "copy": {},
        "scene_manifest": {"scene_id": "missing", "spots": [{"x": 2}]}}
load_domain_pack(pack)  # 通过；未知 scene_manifest 被静默忽略
```

通用化测试想法：对 `scene-manifest.json` 校验唯一 scene/zone/spot ID、`0 <= x,y <= 1`、正容量、合法状态（例如「待生图替换」）和 place/zone 引用；随机生成非法字段，断言错误包含 JSON 路径。

### 8. 多尺度时间

**状态：已验证缺失。** `WorldClock` 以 epoch 和 rate 计算真实时间（`clock.py:9-14`、`30-37`），不是固定游戏 tick。`window_status` 只处理一个窗口的 pending/open/ended（`tick.py:74-79`）。示例调度器按秒运行移动任务（`examples/host_assembly.py:9-13`），未提供 5 分钟 tick、10x 批处理或跳日快进。

最小复现：

```python
from world_harness.clock import WorldClock
from datetime import date
clock = WorldClock(0, date(2026, 1, 1), lambda hour: "day", rate=12)
assert clock.time(0)["hhmm"] == "00:00"
# rate 改为 12/24 会直接改变游戏分钟，没有 tick=5 分钟的固定约束
```

通用化测试想法：用 fake clock 验证暂停不改变逻辑时间；逐次执行 288 个 5 分钟 tick 与 10x 批量执行得到同一 snapshot/hash；跳日先执行当日收尾再从次日 06:00 开始；跨午夜窗口和 DST/epoch 边界分别覆盖。

## 适配边界与复用原则

- city 只在领域层补齐层级场所、排队、班次、记忆证据、计划版本和多尺度时钟，不复制 `NPCHarness` 的固定提交顺序。固定操作由 `harness.py:58-60` 声明并在 `tick`、`_commit_tick`、`advance_paths`、snapshot 操作中锁定。
- 已有的 `ActivityDef`、`WorldGrid`、`Relationship`、`MemoryStore`、`Planner.validate_plan`、snapshot store 和 `TickEngine` 作为适配端口使用。适配器应通过 `Settlement`、`Movement`、`on_encounter` 和 `reconcile` 注入。
- “待验证”项目在接入真实存储或 worker 前必须补集成证据。缺少证据时保持待验证，不把接口存在等同于需求闭环。
- 每项测试应记录命令、vendor commit/版本、seed、原始输出和结论到 `docs/evidence/`；不应把视觉资产或网络调用结果当作引擎能力证明。
