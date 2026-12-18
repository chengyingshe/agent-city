# 真实 LLM 证据运行手册

本文件只说明如何在本地或 Muse 的受控环境生成脱敏证据，不记录任何密钥。

## 配置

在 shell 环境中设置 OpenAI-compatible 服务地址、API key 和模型名。不要写入仓库文件。

```bash
export CITY_LLM_BASE_URL='https://your-openai-compatible-host/v1'
export CITY_LLM_API_KEY='从密钥管理器注入'
export CITY_LLM_MODEL='your-model'
export CITY_LLM_TIMEOUT=2
```

## 运行

```bash
PYTHONPATH=backend:backend/vendor python3 scripts/run_llm_evidence.py \
  | tee docs/evidence/llm-live-redacted.json
```

脚本会验证 `/healthz`，触发一次 tick 外 L1 日计划，触发一次 tick 外 L2 对话，并只输出模型名、数量、fallback 状态与脱敏对话文本。它不会输出 Authorization header 或 API key。

## 通过条件

- `status` 为 `ok`
- `healthz.llm` 为 `true`
- `plan.planned` 大于 0，或明确记录模型失败后的 fallback
- `dialogue.type` 为 `dialogue`，`dialogue.fallback` 为 `false`
- 输出不包含 `CITY_LLM_API_KEY` 的内容

当前仓库环境未提供真实 LLM 环境变量，因此现有 [llm-env-check.txt](evidence/llm-env-check.txt) 记录的是 `blocked`，不能视为真实模型证据。
