from threading import Event
from types import SimpleNamespace

from city.dialogue import DemoProvider, DialogueLimits, DialogueService


def world():
    return SimpleNamespace(tick_no=0, events=[], humans=[SimpleNamespace(id=i) for i in range(1, 5)])


def test_explicit_focus_and_off_by_default():
    sim = world()
    assert DialogueService(sim, DemoProvider()).start_dialogue(1, 2, 'hi').reason == 'focus-only'
    service = DialogueService(sim, focus_ids={1, 2, 99})
    assert service.start_dialogue(1, 3, 'hi').reason == 'focus-only'
    assert service.start_dialogue(1, 99, 'hi').reason == 'unknown-agent'
    assert service.start_dialogue(1, 2, 'hi').reason == 'disabled'
    assert service.stats()['provider_calls'] == 0


def test_pair_cooldown_and_day_rollover():
    sim = world()
    service = DialogueService(sim, DemoProvider(), {1, 2, 3}, DialogueLimits(daily_segments=2))
    result = service.start_dialogue(1, 2, 'hi', turns=99)
    assert result.turns == 6 and result.status == 'completed'
    sim.tick_no = 11
    assert service.start_dialogue(2, 1, 'hi').reason == 'cooldown'
    sim.tick_no = 12
    assert service.start_dialogue(2, 1, 'hi').status == 'completed'
    assert service.start_dialogue(1, 3, 'hi').reason == 'daily-budget'
    assert service.stats()['provider_calls'] == 2
    sim.tick_no = 288
    assert service.stats()['daily_segments'] == 0
    assert service.start_dialogue(1, 3, 'hi').status == 'completed'


def test_failure_is_charged_and_redacted():
    class Broken(DemoProvider):
        def respond(self, prompt, context):
            raise RuntimeError('sensitive')
    sim = world()
    service = DialogueService(sim, Broken(), {1, 2}, DialogueLimits(daily_segments=1))
    assert service.start_dialogue(1, 2, 'private').reason == 'provider-error'
    assert service.start_dialogue(1, 2, 'private').fallback
    assert service.stats()['provider_calls'] == 1
    assert 'private' not in str(service.audit) and 'sensitive' not in str(service.audit)
    assert sim.events[-1]['type'] == 'cognition_fallback'


def test_invalid_and_slow_providers():
    release = Event()
    class Slow(DemoProvider):
        def respond(self, prompt, context):
            release.wait(2)
            return []
    sim = world()
    service = DialogueService(sim, Slow(), {1, 2, 3}, DialogueLimits(timeout_seconds=.02))
    try:
        assert service.start_dialogue(1, 2, 'hi').reason == 'timeout'
        assert service.start_dialogue(1, 3, 'hi').reason == 'busy'
    finally:
        release.set()
    assert DialogueService(sim, Slow(), {1, 2}).start_dialogue(1, 2, 'hi').reason == 'invalid-response'
    assert service.start_dialogue(1, 2, 'x' * 10000).reason == 'invalid-prompt'
