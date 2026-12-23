# Characters 1.1

Posable, animated SVG characters for games.

| Character | Motions | Starts in |
| --- | --- | --- |
| `fox` | `run`, `leap`, `sit` | `run` |
| `knight` | `stand`, `wave` | `stand` |

`leap` plays once, for 0.8 seconds, and goes back to the motion before it.
The others repeat until you play another.

```js
import { createCharacter } from './lib/characters/index.js'

const fox = await createCharacter('fox', { parent: document.body, size: 160 })
fox.play('leap')

let last = performance.now()
function frame(now) {
  fox.update((now - last) / 1000)
  last = now
  requestAnimationFrame(frame)
}
requestAnimationFrame(frame)
```

- `update(seconds)` takes the seconds since the last call. Nothing moves
  without it.
- `play(name)` throws for a motion the character doesn't have.
- `motion` is the one playing, `el` is the SVG element, and `remove()`
  takes the character off the page.
- `size` is the width and height in pixels. The ground is the bottom edge.
  Characters face right. For left, set `el.style.transform = 'scaleX(-1)'`.

## Limits

- It loads `lib/characters/palettes.json` by its path from the page.
- There is no sound and no collision box.

## Changes

- **1.1**: added `knight`. The fox's `jump` is now `leap`, so rename it
  where you play it.
- **1.0**: `fox`.
