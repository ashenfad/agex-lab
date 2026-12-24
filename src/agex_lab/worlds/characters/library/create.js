import { draw } from './draw.js'
import { MODELS } from './models.js'
import { RELEASE } from './release.js'

let palettes

export async function createCharacter(name, { parent = document.body, size = 160, motion } = {}) {
  const model = MODELS[name]
  if (!model) throw new Error(`No character "${name}". There are: ${Object.keys(MODELS).join(', ')}`)
  palettes ??= fetch('lib/characters/palettes.json').then((reply) => reply.json())
  const { el, pose } = draw(model, (await palettes)[name], size)
  el.dataset.character = name
  el.dataset.release = RELEASE
  parent.append(el)

  let clock = 0
  let now = null
  let before = null
  const character = {
    el,
    get motion() { return now },
    play(next) {
      if (!model.motions[next]) throw new Error(`${name} has no motion "${next}". It has: ${Object.keys(model.motions).join(', ')}`)
      if (next === now) return
      if (!model.motions[now]?.once) before = now
      now = next
      clock = 0
      el.dataset.motion = next
      pose(model.motions[now].at(0))
    },
    update(seconds) {
      clock += seconds
      const { once, at } = model.motions[now]
      if (once && clock >= once) return character.play(before ?? model.rest)
      pose(at(clock))
    },
    remove() { el.remove() },
  }
  character.play(motion ?? model.rest)
  return character
}
