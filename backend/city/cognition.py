from __future__ import annotations
class CognitionProvider:
    enabled=False
    def generate(self, humans, tick): raise RuntimeError("llm-disabled")
class L1Worker:
    def __init__(self, provider=None): self.provider=provider or CognitionProvider(); self.fallbacks=0
    def outside_tick(self, humans, tick):
        if not self.provider.enabled: return {}
        try: return self.provider.generate(humans,tick)
        except Exception:
            self.fallbacks+=1; return {}

    @property
    def fallback_count(self):
        return self.fallbacks

def validate_plan(plan, places):
    if not isinstance(plan,list): raise ValueError("plan must be list")
    for slot in plan:
        if slot.get("place") not in places or slot.get("end",0)<=slot.get("start",0): raise ValueError("invalid plan")
    return plan
