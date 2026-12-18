"""Single-process local observatory. Demo providers never use the network."""
import asyncio
from fastapi import FastAPI, Query
from .simulation import CitySimulation
from .batches import Batches, DemoProvider as Planner
from .dialogue import DialogueService, DemoProvider as Speaker
from .invite import Invite, TOPIC
from .llm_provider import OpenAICompatibleProvider


def create_app(simulation=None):
    sim = simulation or CitySimulation(seed=42, count=120)
    if simulation is None:
        sim.invite = Invite()
    llm = OpenAICompatibleProvider.from_env()
    planner = Batches(llm if llm.enabled else Planner())
    dialogue = DialogueService(sim, llm if llm.enabled else Speaker(), focus_ids={1, 2})
    app = FastAPI(title='Agent City')
    gate = asyncio.Lock()
    daily = {}

    def view():
        data = sim.snapshot()
        depths, chains = {}, []
        for event in sim.events:
            if event['type'] == TOPIC and event['action'] == 'chat':
                source, target = event['sender'], event['agent_id']
                depths[target] = depths.get(source, 0) + 1
                chains.append({'from':source, 'to':target, 'tick':event['tick'], 'depth':depths[target]})
        for row, h in zip(data['agents'], sim.humans):
            plan = getattr(h, 'next_plan', None)
            if plan and plan['day']==sim.tick_no//288 and plan['version']==h.plan_version:
                row['schedule'] = plan['slots']
        data['seed'] = sim.seed
        data['metrics'] = dict(batches=daily.get(sim.tick_no//288, 0), chains=chains,
                               dialogues=dialogue.completed,
                               fallbacks=sum(e['type']=='cognition_fallback' for e in sim.events),
                               cost_units=sum(daily.values()) + dialogue.provider_calls,
                               llm=llm.status(), dialogue=dialogue.stats(),
                               l1_audit=[e for e in sim.events if e.get('type') == 'cognition_audit'][-20:],
                               l2_audit=dialogue.audit[-50:])
        data['provider'] = llm.status()
        return data

    @app.get('/healthz')
    async def healthz():
        return {'ok': True, 'llm': llm.enabled, 'model': llm.model if llm.enabled else None}

    @app.get('/snapshot')
    async def snapshot():
        return view()

    @app.get('/events')
    async def events():
        rows = []
        for event in sim.events[-200:]:
            row = dict(event)
            if 'description' not in row:
                name = next((h.name for h in sim.humans if h.id == row.get('agent_id')), f"居民{row.get('agent_id', '')}")
                row['description'] = f"{name} 在 {row.get('place', '城市')} 进行 {row.get('activity', row.get('type', '活动'))}"
            rows.append(row)
        return rows

    @app.post('/advance')
    async def advance(ticks: int = Query(1, ge=1, le=288)):
        async with gate:
            for _ in range(ticks):
                day, offset = divmod(sim.tick_no, 288)
                if offset == 0:
                    result = await planner.run(sim)
                    daily[day] = result['calls']
                    sim.events.append(dict(type='cognition_audit', level='L1', tick=sim.tick_no, audit=result['audit'], planned=result['planned'], fallbacks=result['fallbacks']))
                await sim.harness.tick()
                if offset == 72 and len(sim.humans)>=2:
                    dialogue.start_dialogue(1, 2, '今天的早餐')
                await asyncio.sleep(0)
            return view()

    return app
