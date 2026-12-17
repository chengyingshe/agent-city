from __future__ import annotations
import json
from dataclasses import dataclass
from pathlib import Path

@dataclass(frozen=True)
class Spot:
    id: str; zone: str; x: float; y: float; capacity: int
@dataclass(frozen=True)
class Place:
    id: str; district: str; spots: tuple[Spot, ...]

class CityDomain:
    def __init__(self, manifest_path=None):
        path = Path(manifest_path or Path(__file__).parents[2]/"assets/scene-manifest.json")
        data=json.loads(path.read_text())
        self.status=data["status"]; self.canvas=data["canvas"]
        self.places={p["scene_id"]: Place(p["scene_id"],p["district"],tuple(Spot(s["id"],s["zone"],float(s["x"]),float(s["y"]),int(s["capacity"])) for s in p["spots"])) for p in data["scenes"]}
        if len(self.places["home"].spots) == 1:
            base=self.places["home"].spots[0]
            self.places["home"]=Place("home",self.places["home"].district,tuple(Spot(f"home.bedroom.{i}",base.zone,base.x+(i%5)*.04,base.y+(i//5)*.04,3) for i in range(1,11)))
        self._validate()
    def _validate(self):
        assert set(self.places)=={"home","school","company","gym","bar","hospital"}
        for place in self.places.values():
            assert place.spots
            for spot in place.spots:
                assert 0 <= spot.x <= 1 and 0 <= spot.y <= 1 and spot.capacity > 0
    def spot(self, place_id, preferred=None):
        spots=self.places[place_id].spots
        return next((s for s in spots if s.id==preferred), spots[0])
    def as_dict(self):
        return {"status":self.status,"canvas":self.canvas,"places":{p.id:{"district":p.district,"spots":[s.__dict__ for s in p.spots]} for p in self.places.values()}}
