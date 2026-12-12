# Third-party art in web/assets

## web/assets/aitown/

Copied unchanged from a16z-infra/ai-town at commit 9a1bd4c5896a93cba8192b82c887ac1138f60294:

- `gentle-obj.png`: the tile sheet.
- `32x32folk.png`: the character walk sheet.
- `spritesheets/` and `animations/`.
- `gentle-map.js`: ai-town's `data/gentle.js` map, re-wrapped as `window.VILLAGE_MAP`. Only the wrapper and the tileset path changed.

The ai-town code and repository are MIT licensed, Copyright (c) 2023 a16z-infra. The full notice is in `aitown/LICENSE-ai-town.txt`.

We do not use ai-town's character names, its story or its engine. The village layout, the buildings, the beats and the HUD are ours.

## Art credits, as ai-town's README lists them

The licences below were read from each OpenGameArt page on 2026-12-12.

| Asset | Author | Licence on the page |
|---|---|---|
| https://opengameart.org/content/16x16-game-assets | George Bailey (OpenGameArt user George_) | CC-BY 4.0 |
| https://opengameart.org/content/16x16-rpg-tileset | hilau | CC-BY-SA 3.0, GPL 3.0 |
| https://opengameart.org/content/tiny-rpg-forest | ansimuz | CC0 |

ai-town's README does not say which tiles in `gentle-obj.png` come from which pack, so the whole sheet is treated as carrying all three licences. Any change we make to that art stays under CC-BY-SA 3.0.

ai-town's README also credits Mounir Tohami's pixel-art GUI elements. We do not ship any of them.

## Not third-party

- The buildings, signs, notice board, coins, stamps and cat are drawn in code in `web/arena.html`.
- The trace in `web/traces/` is our own run, 20261212T133900Z-paidmodel-dd0a8f.
