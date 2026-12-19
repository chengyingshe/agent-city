"""One L2 service per city. Invoke only outside the simulation pipeline."""
from __future__ import annotations

from dataclasses import dataclass
from threading import Lock, Thread
from time import perf_counter


@dataclass(frozen=True)
class DialogueLimits:
    daily_segments: int = 20
    max_turns: int = 6
    cooldown_ticks: int = 12
    max_chars: int = 400
    timeout_seconds: float = 60.0
    prompt_chars: int = 800

    def __post_init__(self):
        for value, ceiling in ((self.daily_segments, 20), (self.max_turns, 6),
                               (self.max_chars, 400), (self.prompt_chars, 800)):
            if type(value) is not int or not 1 <= value <= ceiling:
                raise ValueError('invalid L2 limit')
        if not 0 < self.timeout_seconds <= 120 or self.cooldown_ticks < 12:
            raise ValueError('invalid L2 timing')


@dataclass(frozen=True)
class DialogueResult:
    status: str
    turns: int = 0
    text: str = ''
    reason: str | None = None
    fallback: bool = False


class DemoProvider:
    """Local only. A single request returns the entire alternating segment."""
    enabled = True

    def respond(self, prompt, context):
        lines = [f'听说了{prompt[:30]}吗？', '刚听说，想一起去看看。',
                 '那今晚有空吗？', '下班后可以。', '好，门口见。', '一言为定。']
        return lines[:context['turns']]


class DialogueService:
    def __init__(self, simulation, provider=None, focus_ids=None, limits=None):
        self.simulation = simulation
        self.provider = provider
        self.focus_ids = frozenset(focus_ids or ())
        self.limits = limits or DialogueLimits()
        self._lock = Lock()
        self._pending = None
        self._day = -1
        self._daily_segments = 0
        self._last_tick = {}
        self.audit = []
        self.fallbacks = self.completed = self.provider_calls = 0

    def _reset_day(self, tick):
        if tick // 288 != self._day:
            self._day, self._daily_segments = tick // 288, 0

    def _check(self, pair, prompt, tick):
        if pair[0] == pair[1]:
            return 'same-agent'
        if not set(pair).issubset(self.focus_ids):
            return 'focus-only'
        if not set(pair).issubset(h.id for h in self.simulation.humans):
            return 'unknown-agent'
        if not isinstance(prompt, str) or len(prompt) > self.limits.prompt_chars or not prompt.strip():
            return 'invalid-prompt'
        if not getattr(self.provider, 'enabled', False):
            return 'disabled'
        if self._daily_segments >= self.limits.daily_segments:
            return 'daily-budget'
        if pair in self._last_tick and tick - self._last_tick[pair] < self.limits.cooldown_ticks:
            return 'cooldown'
        if self._pending and self._pending.is_alive():
            return 'busy'
        return None

    def _request(self, prompt, tick, pair, turns):
        # Never pass live city state into the worker. Ignore late responses and
        # refuse further calls while a timed-out provider is still running.
        reply = []
        people = []
        humans = {h.id: h for h in self.simulation.humans}
        for agent_id in pair:
            h = humans.get(agent_id)
            if h:
                memory_store = getattr(self.simulation, 'memory', None)
                memories = memory_store.recall(agent_id, prompt, tick, limit=3) if memory_store else []
                people.append({'id': h.id, 'name': getattr(h, 'name', f'居民{h.id}'),
                                'persona': {'occupation': getattr(h, 'occupation', '居民'),
                                            'age': getattr(h, 'age', None),
                                            'traits': list(getattr(h, 'traits', ()))},
                                'needs': dict(getattr(h, 'needs', {})),
                                'place': getattr(h, 'place', None), 'spot': getattr(h, 'spot', None),
                                'currently': getattr(h, 'currently', getattr(h, 'activity', None)),
                                'relations': dict(getattr(h, 'relations', {})),
                                'memories': [getattr(m, 'content', str(m)) for m in memories]})
        context = {'tick': tick, 'agent_ids': pair, 'people': people, 'turns': turns,
                   'max_chars': self.limits.max_chars, 'timeout_seconds': self.limits.timeout_seconds}

        def invoke():
            try:
                reply.append(self.provider.respond(prompt, context))
            except Exception:
                return  # Never log provider errors containing credentials.

        self._pending = Thread(target=invoke, daemon=True)
        self._pending.start()
        self._pending.join(self.limits.timeout_seconds)
        if self._pending.is_alive():
            return 'timeout', None
        if not reply:
            return 'provider-error', None
        lines = reply[0]
        if (not isinstance(lines, list) or not 1 <= len(lines) <= turns
                or any(not isinstance(s, str) or len(s) > self.limits.max_chars
                       or not s.strip() or '\n' in s for s in lines)
                or sum(map(len, lines)) + len(lines) - 1 > self.limits.max_chars):
            return 'invalid-response', None
        return None, DialogueResult('completed', len(lines), '\n'.join(lines))

    def start_dialogue(self, a: int, b: int, prompt: str, turns: int = 2) -> DialogueResult:
        with self._lock:
            tick = self.simulation.tick_no
            self._reset_day(tick)
            pair = tuple(sorted((a, b)))
            started = perf_counter()
            reason = self._check(pair, prompt, tick)
            called = reason is None
            if called:
                turns = min(max(1, int(turns)), self.limits.max_turns)
                self._daily_segments += 1
                self.provider_calls += 1
                self._last_tick[pair] = tick
                reason, result = self._request(prompt, tick, (a, b), turns)
            if reason:
                self.fallbacks += 1
                result = DialogueResult('fallback', 1, '我们稍后再聊。', reason, True)
            else:
                self.completed += 1
            event = {'type': 'cognition_fallback' if reason else 'dialogue', 'level': 'L2',
                     'tick': tick, 'agent_ids': [a, b], 'status': result.status,
                     'reason': reason, 'turns': result.turns, 'fallback': result.fallback,
                     'text': result.text, 'provider': type(self.provider).__name__}
            self.simulation.events.append(event)
            self.audit.append({**event, 'provider_called': called,
                               'prompt_chars': len(prompt) if called else 0,
                               'prompt_limit': self.limits.prompt_chars,
                               'latency_ms': round((perf_counter() - started) * 1000, 3)})
            return result

    def stats(self):
        with self._lock:
            self._reset_day(self.simulation.tick_no)
            return {'day': self._day, 'daily_segments': self._daily_segments,
                    'daily_limit': self.limits.daily_segments, 'fallbacks': self.fallbacks,
                    'audit_events': len(self.audit), 'completed': self.completed,
                    'provider_calls': self.provider_calls}
