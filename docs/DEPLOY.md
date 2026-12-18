# Agent City 本地部署材料

这套材料只描述部署方式，本轮没有执行部署。

## 组成

- `api` 使用根目录 `Dockerfile`，启动 FastAPI `/snapshot`、`/events` 和 `/healthz`。
- `web` 使用 `web/Dockerfile` 和 Nginx，页面从 API 读取真实 snapshot 和事件，不含 fixture 数据。
- `compose.yaml` 只编排本地 API 与 Web 两个服务。

## 运行

```bash
docker compose build
docker compose up
```

打开 `http://127.0.0.1:8080`。API 可用 `http://127.0.0.1:8000/snapshot` 验证。

## 约束

- 默认 LLM 关闭，API 使用确定性本地模拟。
- 不在 Docker build 中注入密钥。
- 本文件没有部署到任何服务器，也没有包含生产数据库、域名或 TLS 配置。
- 生产部署前应替换内存模拟存储，配置反向代理、持久化数据库和密钥管理。
