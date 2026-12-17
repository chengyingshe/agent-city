# Phase 1 本地复验

仓库根目录执行。后端使用仓内 world-harness，另需 fastapi、uvicorn、httpx、pytest。前端先 npm ci。

```sh
PYTHONPATH=backend:backend/vendor python3 -m uvicorn city.api:create_app --factory --host 127.0.0.1 --port 8000
# 另一终端
npm run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

浏览器实测（seed 42，新进程）：打开 5173，点单步，第 1 tick 显示 120 人、12 场景、住宅 119 个头像、4 批。页面内 POST /advance?ticks=216 后等待轮询，点酒吧，读到第 217 tick，24 个头像，21 条传播记录，4 批、0 降级、1 段对话、5 成本单位。一个单位代表一次本地 provider 调用，无外部账单。推进由客户端触发，多客户端共用进程内城市。首测 favicon 返回 404，已加空图标链接。

```sh
python3 scripts/run_simulation.py --agents 120 --days 7 --seed 42  # 独立运行两次
python3 scripts/run_simulation.py --agents 300 --days 1 --seed 42
python3 scripts/probe_batches.py
python3 scripts/probe_dialogue.py
python3 scripts/probe_invite.py
python3 -m pytest backend/tests -q
node --test src/observer.test.js
npm run build
```

双跑与压力测试使用 L0。进场仅计跨场所，初始住宅不计入场。平均停留按累计人次 tick 除以进场数。week_min 覆盖全部 tick。邀请实验独立于 L1/L2，同点位居民在早餐、上班及休闲开始时对话。收到邀请者按规则前往酒吧，24/24 知情者到场，占全城 24/120。传播链由日志重放，到场率不能外推为自主赴约概率。
