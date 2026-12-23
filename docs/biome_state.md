# Pomera Biome State

`biome_state.json` is the ecological state layer for the Pomera thought world.
It converts diary analysis reports into a large-scale biome: climate, terrain,
flora, fauna, landforms, and landmark seeds.

## Generate

```bash
python3 scripts/generate_biome_state.py
```

This writes:

- `biome_state.json`
- `biome_state.js`

The JS file exposes the same payload as:

```js
window.BIOME_STATE
```

## Inputs

Default inputs are:

- `reports/*_report.md`
- matching files in `diary/`

The script extracts the JSON object embedded in each report and reads:

- `emotion_flow`
- `gravity_map`
- `antigravity_actions`
- `insights`
- `family_digest`
- `blog_seeds`
- `blog_ideas`
- `knowbe`
- `saiteki`

## Ecological Model

The script maps diary signals into climate axes:

- `writing`: how much the world has been cultivated by writing
- `light`: positive affect, insight, and energy
- `moisture`: family connection, rest, care, and emotional circulation
- `warmth`: creative heat and forward motion
- `pressure`: unresolved constraints, fatigue, and task gravity
- `disturbance`: schedule density, urgency, and active tasks
- `fertility`: writing volume, insights, actions, and energy sources
- `biodiversity`: diversity of life domains and themes
- `clarity`: insights and actions offsetting constraints

It then derives player-facing life signals:

- `stress`: unresolved pressure, anxiety, and emotional load
- `recovery`: rest, relief, shared joy, and stabilizing energy
- `connection`: family care and daily-life warmth
- `agency`: concrete antigravity actions and insights
- `creativeHeat`: creative output, blog seeds, and playful momentum
- `fatigue`: body pain, tiredness, and health friction
- `uncertainty`: unclear requirements, vague worries, and indecision
- `maintenanceDebt`: tasks, schedules, errands, and upkeep load
- `waterStability`: whether rivers, lakes, and wells can stay healthy
- `settlementHealth`: whether people can live in the biome without strain
- `repairCapacity`: whether bridges, pumps, and roads can be maintained

The natural world is generated in this order:

1. pressure and clarity shape mountains, ridges, and crystal highlands
2. recovery and moisture create springs
3. springs flow downhill into rivers and a lower basin lake
4. wetlands form around overflow and unclear emotional ground
5. settlements prefer flat, water-adjacent, flood-safe terrain
6. stress, fatigue, and maintenance debt can strain roads, pumps, and districts

## Renderer Contract

Use these fields in Phaser:

- `globalBiome`: overall look and palette
- `diarySignals`: emotional/life-state signals derived from diary analysis
- `worldLayers`: terrain model, hydrology, settlements, and stress ecology
- `zones[]`: per-area biome, climate, spawn weights, and patches
- `zones[].patches[]`: tile-level terrain, water, landform, condition, and decoration hints
- `zones[].spawnWeights`: preferred sprite distribution
- `features[]`: named ecological landmarks derived from diary events
- `structures[]`: multi-tile structures derived from high-intensity features,
  plus civic lots such as housing, fields, markets, workshops, clinics, studios,
  and watch posts
- `transit`: rail, paths, moving resident routes, and light-agent routes

The current map is intentionally a single continuous biome:

- `world`

The current preview logical size is `72 x 72` tiles. This is intentionally
smaller than the earlier city-simulation-scale prototype so the composition,
landmarks, and daily-life details can be judged before scaling back up.
Renderer code may show the whole map as an overview or crop/pan through it.
Structures intentionally occupy multiple
tiles, so one diary feature can become a district, massif, garden block, campus,
or station instead of a one-tile object. Civic lots are generated around the
settlement districts to make the map read as a place where people live, work,
repair infrastructure, rest, and create.

## Neo4j Scope

The first natural-biome implementation does not require a Neo4j node/edge
migration. The existing graph already stores durable concepts such as tasks,
issues, emotions, insights, solutions, and diary mentions. The biome generator
can derive `diarySignals` from report JSON and graph-derived analysis output.

Future Neo4j enrichment is still useful once the visual rules stabilize:

- add signal properties to existing nodes, such as `stress_score`,
  `recovery_score`, `agency_score`, `fatigue_score`, and `maintenance_score`
- add relationships such as `負荷を与える`, `回復させる`, `水源になる`,
  `整備する`, and `荒廃リスクになる`
- keep biome-specific terrain, rivers, lakes, and tile state outside Neo4j
  unless they become long-lived gameplay entities

## Current Biome Logic

The classification intentionally produces one mixed ecosystem rather than
separate private/work/shared islands. A person is not four boxes; family, work,
creative heat, fatigue, and insight should leave different ecological signatures
inside the same landmass.

Examples:

- family and care -> `炉辺の照葉森`
- insight and pressure -> `結晶の高地`
- creative heat -> `熾火の草原`
- many mixed life domains -> `日記の混交林`
- anxiety and low visibility -> `内省の霧湿地`
- heavy unresolved constraints -> `重力の岩稜`
