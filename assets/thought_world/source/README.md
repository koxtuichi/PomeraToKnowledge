# Thought World Sprite Source

This folder keeps the source image and QA preview for the current thought-world
sprite set.

## Current Set

- Source atlas: `ai_sprite_atlas_20260521.png`
- Extracted preview: `ai_sprite_preview_20260521.png`
- Extract command:

```bash
python3 scripts/extract_thought_world_atlas.py \
  assets/thought_world/source/ai_sprite_atlas_20260521.png \
  --out-dir assets/thought_world \
  --preview assets/thought_world/source/ai_sprite_preview_20260521.png
```

## Generation Prompt

Use case: stylized-concept

Asset type: 2D game sprite atlas reference for a personal diary biome game

Primary request: Create a cohesive isometric hand-painted pixel-art sprite sheet
for a reflective diary world. Include 17 distinct objects: diary shrine, wooden
task board, stone cave entrance, stacked crates, glowing crystal, small farm
plot, flag marker, sacred flame, flower patch, soft mist wisp, ore vein, small
traveler/person, standing stone, canvas tent, leafy tree, watchtower, wooden
bridge.

Scene/backdrop: Place each object in its own equal cell on a perfectly flat solid
#ff00ff chroma-key background for background removal. No scenery connecting the
cells.

Style: premium cozy fantasy strategy-game assets, Aseprite-like pixel art with
painterly polish, isometric 3/4 view, warm shadows, crisp silhouette, readable
at small size, earthy colors with jewel-like accents.

Layout: 4 columns by 5 rows grid, generous padding around every object, each
object centered in its cell, no labels, no text, no watermark.

Avoid: UI, extra characters, messy backgrounds, photorealism, blur, gradients in
the chroma-key background, text, logos.
