from city.simulation import CitySimulation


def test_city_week():
    sim = CitySimulation(42,120)
    assert len(sim.domain.places)==12
    r = sim.run(2016)
    assert sum(r['dwell_ticks_by_place'].values())==120*2016
    assert min(r['average_dwell_ticks'].values())>=6
    assert not r['stuck_agents'] and r['max_entries_per_agent_per_day']<=12
    assert r['queue_observations']<2000
    assert min(r['week_min'].values())>=5
    for key in r['week_min']:
        assert 30<=r['needs'][key+'_mean']<=90
    assert r['ledger']['wages']>0 and r['ledger']['spending']>0
    assert abs(sum(h.needs['money'] for h in sim.humans)-120*80-r['ledger']['wages']+r['ledger']['spending'])<.01


def test_fifo_and_timeout():
    sim=CitySimulation(42,51)
    for h in sim.humans:
        h.seed_hospital_until_tick=0
        h.schedule=[dict(start=0,end=1440,place='bar',activity='social')]
    sim.tick()
    assert list(sim.waiting)==[49,50,51]
    sim.humans[0].needs['health']=20
    sim.tick()
    assert sim.humans[48].place=='bar' and list(sim.waiting)==[50,51]
    sim.run(5)
    assert not sim.waiting and sim.humans[-1].place=='home'
    # At midnight all seats are released. Isolate a continuously blocked resident.
    frozen=CitySimulation(42,1)
    frozen.humans[0].commit_until_tick=300
    frozen.run(310)
    assert frozen.report()['stuck_agents']==[1]
