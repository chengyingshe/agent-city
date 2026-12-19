# Agent City

Agent City 是建立在独立 `world-harness` 引擎之上的 120 人 LLM 驱动城市模拟与在线围观界面。在线围观地址为 **city.maxime-she.site**。项目把居民的确定性日常、需求、记忆、关系和认知计划组合成一个可回放的城市。

> English summary — Agent City is a 120-human, LLM-assisted city built as a consumer of the independent world-harness engine. Deterministic ticks run the world. L0 rules protect liveness, L1 creates bounded daily plans off-tick, and L2 serves focused conversations off-tick. The web observer reads live snapshots and events.

## 定位与架构

```text
FastAPI / Web Observer
        │ /snapshot /events /advance
        ▼
City DomainPack ── HumanHarness ── world-harness TickEngine
        │                 │
        │                 └─ deterministic tick, needs, movement, encounters
        ├─ L0 rules for every resident
        ├─ L1 off-tick daily batch plans ── OpenAI-compatible provider
        └─ L2 off-tick focused dialogue ── OpenAI-compatible provider
```

数据流是 `snapshot → 观察台`，或 `advance → L1/L2 worker → read-only plan/dialogue → deterministic tick → snapshot/events`。LLM 永不进入 tick。没有 key 时 L0 仍独立运行，并在 API 和页面中明确显示 Demo fallback。

## 12 个场景与角色原型

场景包括住宅、学校、公司、健身房、酒吧、医院、工厂、咖啡馆、公园、超市、图书馆和车站。角色按职业映射到 student、teacher、engineer、doctor、bartender、factory-worker、office-worker、clerk、trainer、librarian 等原型，并使用 activity/walk 表切片显示。

## 快速开始

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e 'backend[test]'
PYTHONPATH=backend:backend/vendor uvicorn city.api:create_app --factory --reload
npm install
npm run dev
```

无 key 时直接运行即可，页面会显示 `Demo fallback`。配置真实 OpenAI-compatible 服务时只通过环境变量注入：

```bash
export CITY_LLM_BASE_URL='https://your-provider.example/v1'
export CITY_LLM_API_KEY='由密钥管理器注入'
export CITY_LLM_MODEL='your-model'
export CITY_LLM_TIMEOUT=240
```

真实调用与脱敏证据流程见 [docs/LLM-EVIDENCE.md](docs/LLM-EVIDENCE.md)。

## API

- `GET /healthz` 返回服务状态、是否启用 LLM 和模型名，不返回密钥。
- `GET /snapshot` 返回时钟、居民 persona、needs、spot、计划、记忆、关系、metrics 和 provider 状态。
- `GET /events` 返回最近事件及中文描述、fallback 和对话记录。
- `POST /advance?ticks=N` 在 tick 外先运行当日 L1，再推进 N 个确定性 tick，并触发预算内 L2 对话。

## 部署

本地 Docker 材料位于 [Dockerfile](Dockerfile)、[compose.yaml](compose.yaml) 和 [web/Dockerfile](web/Dockerfile)。完整说明见 [docs/DEPLOY.md](docs/DEPLOY.md)。部署由 Muse 执行，本仓库只保留可复现材料。

## 目录结构

```text
backend/city/       DomainPack、HumanHarness、simulation、L1/L2、API
backend/tests/      后端和 provider 契约测试
src/                Vite Web 观察台
public/assets/      v2 场景图和角色原型表
assets/             场景 manifest 与 Godot 资源
 godot-client/      只读表现层与 Godot 验收证据
docs/               设计、引擎缺口、部署和证据
```

## 测试

```bash
PYTHONPATH=backend:backend/vendor python3 -m pytest -q backend/tests
npm run build
```

## 路线图

- Phase 0：30 人、6 场景、确定性模拟与可观察 Web 切片。
- Phase 1：120 人、12 场景、分层认知、关系和涌现验证。
- Phase 2：用户入城、外部 agent 通过 MCP/API 入驻、自建场所和权限边界。
- 后续：开放式 agent world、多城和长期社会演化。

## 与 world-harness 的关系

`world-harness` 是独立引擎项目，Agent City 是采用者。City 通过 `HumanHarness`、DomainPack、snapshot 和认知 worker 接入引擎，不把引擎从其他项目提取，也不覆写引擎固定 tick 提交顺序。当前仓库保留 vendor 方式，submodule 化由另一条线处理。

## LICENSE

City 代码和配置的许可信息以仓库现有 LICENSE 文件为准。`world-harness` 作为独立项目遵循其自身许可证。生图场景和角色资产的来源、状态与替换约定记录在 manifest 和证据文档中。
