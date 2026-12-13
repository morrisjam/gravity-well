# Pilot portraits

The five playable fighters share a set of layered Inkscape drawings across fighter select, the HUD, match introductions, victory screens and Arcade endings. Each SVG is both the editable drawing and the game asset. Keep its square viewBox and use self-contained paths so it works in both an image element and a CSS background.

Use `src/view/pilotPortraits.ts` to resolve `<character>/<expression>.svg`. The HUD preloads the eight expressions for each selected fighter.

| Character folder | Fighter |
| --- | --- |
| vanguard | Vigil |
| duelist | The Hollow |
| abyssal | The Abyssal |
| bell | Carillon |
| void_seer | Void Seer |

The match expressions are focused, straining, fierce, hurt, desperate, shocked, triumphant and defeated. Vigil, the Hollow and the Abyssal also have a `standin.svg` for the existing fallback path. All five fighters have full sets, so the game normally shows only the eight match drawings.

## Art history

James approved the ink redraws on 13 December 2026, including Vigil’s revised defeat and stand-in. AI assistants plotted the paths in Inkscape using the previous portraits as references. The earlier generated artwork and its provenance are in `art/reference/portraits/generated/`. The opening film has its own assets.

When revising a portrait, check the large crop in the picker and the small circular HUD crop with both team colours. Keep the eye line and clothing stable between expressions unless the pose changes.
