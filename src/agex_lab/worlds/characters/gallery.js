import { createCharacter } from './lib/characters/index.js'

const cast = [
  await createCharacter('fox'),
  await createCharacter('fox', { motion: 'sit' }),
  await createCharacter('knight'),
  await createCharacter('knight', { motion: 'wave' }),
]
cast[0].el.addEventListener('click', () => cast[0].play('leap'))

let last = performance.now()
requestAnimationFrame(function frame(now) {
  for (const character of cast) character.update((now - last) / 1000)
  last = now
  requestAnimationFrame(frame)
})
