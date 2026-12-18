# Agent City 统一地图数据模型

版本：`map-data-v1`。模型服务 12 个场景；当前只有 `cafe` 已切成 tile map，其余 11 个场景继续使用 Muse 场景图和同一份 spot manifest。

## 数据边界

`assets/scene-manifest.json` 是后端 DomainPack 与表现层共享的点位事实来源。每个场景都有 `scene_id`、`district` 和 `spots`。spot 的 `id`、`zone`、`x/y`、容量和 reroute 字段必须与 `backend/city/domain.py::CityDomain` 读取的值一致；Godot 不复制或改写这些点位。

场景切片数据使用 `assets/map-schema.json` 定义的 `map-data-v1`：

```json
{
  "version": 1,
  "tile_size": 32,
  "width": 36,
  "height": 24,
  "layers": {
    "ground": "all",
    "walls": [[x1,y1,x2,y2]],
    "furniture": [[x,y]],
    "foreground": [[x,y]],
    "collision": [[x1,y1,x2,y2]]
  },
  "spots": {"cafe.tables.1": [8,5]},
  "navigation": "astar_grid_4_connected"
}
```

`ground` 是完整底层；`walls`、`furniture` 和 `foreground` 是可绘制层；`collision` 是不可通行的矩形段，运行时展开为 solid tile；`spots` 是 tile 坐标，必须与 scene manifest 中同名 spot 对齐；`navigation` 固定为四连通 A*，禁止对角线穿过家具角点。

场景尚未切片时不伪造 map 文件：它们仍使用 `scene-manifest.json` 的 normalized spot 坐标和场景图。未来新增切片只需在对应 scene 增加同一结构的 `map` 引用，不改变后端 spot API。

## 校验规则

`scripts/validate_map_data.py` 执行以下门槛：

1. manifest 必须包含 12 个唯一 scene；每个 scene 的 spot ID 唯一且坐标在 `[0,1]`。
2. scene 内每个 spot 的 `reroute` 只能引用同一 scene 的其他 spot。
3. map 的 tile、宽高、图层和导航字段符合 schema；所有 tile 在网格范围内。
4. map 的 spot ID 必须与该 scene 的 manifest spot ID 集合完全相等；spot tile 不得落在 collision tile。
5. cafe 的 map 引用必须存在；其他场景可以暂时没有 map，但仍通过同一 manifest 规则。

运行：

```bash
python3 scripts/validate_map_data.py
```

## Godot 映射

Godot 只读取 map JSON 和 `/snapshot`。`cafe.gd` 把 collision 展开到 `AStarGrid2D`，把 furniture/walls 画为 tile overlay，并将 snapshot 的 spot ID 映射到 map tile。路径由 Godot 表现层消费，模拟 tick 和 DomainPack 不被修改。
