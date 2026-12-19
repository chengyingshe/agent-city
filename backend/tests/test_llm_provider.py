import asyncio
import json

from city.llm_provider import OpenAICompatibleProvider


def test_disabled_provider_is_explicit():
    provider = OpenAICompatibleProvider('', '', '')
    assert provider.enabled is False
    assert provider.status() == {'enabled': False, 'model': None}


def test_l1_and_l2_parse_openai_compatible_payload(monkeypatch):
    provider = OpenAICompatibleProvider('https://llm.test/v1', 'secret', 'city-model')
    responses = [
        {'choices': [{'message': {'content': '{"1":[{"start":0,"end":1440,"place":"home","activity":"sleep"}]}'}}]},
        {'choices': [{'message': {'content': '["林晓：我今天想去公园走走。"]'}}]},
    ]

    class Response:
        def __init__(self, value): self.value = value
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def read(self): return json.dumps(self.value, ensure_ascii=False).encode()

    captured = []
    def fake_urlopen(req, timeout):
        captured.append((req.full_url, req.get_header('Authorization'), req.get_header('User-agent'), timeout, json.loads(req.data)))
        return Response(responses.pop(0))

    monkeypatch.setattr('city.llm_provider.request.urlopen', fake_urlopen)
    plans = asyncio.run(provider.generate([{'id': 1, 'name': '林晓1'}], day=0))
    lines = provider.respond('去哪里？', {'people': [{'name': '林晓1'}], 'turns': 1, 'max_chars': 100})
    assert plans[1][0]['place'] == 'home'
    assert lines == ['林晓：我今天想去公园走走。']
    assert provider.calls == 2
    assert captured[0][0].endswith('/chat/completions')
    assert captured[0][1] == 'Bearer secret'
    assert captured[0][2] == 'agent-city/1.0'
    assert captured[0][3] == 240.0
    assert captured[0][4]['model'] == 'city-model'


def test_invalid_timeout_env_falls_back_to_safe_default(monkeypatch):
    monkeypatch.setenv('CITY_LLM_TIMEOUT', 'bad')
    assert OpenAICompatibleProvider.from_env().timeout == 2.0


def test_malformed_completion_is_rejected(monkeypatch):
    provider = OpenAICompatibleProvider('https://llm.test/v1', 'secret', 'city-model')
    class Response:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def read(self): return b'{"choices": []}'
    monkeypatch.setattr('city.llm_provider.request.urlopen', lambda *args, **kwargs: Response())
    import pytest
    with pytest.raises(ValueError, match='invalid-chat-completion-response'):
        provider._complete('system', 'user')
