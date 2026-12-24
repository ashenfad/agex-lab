import { createCharacter } from './lib/characters/index.js'

const fox = await createCharacter('fox', { parent: document.getElementById('stage') })
const score = document.getElementById('score')
let jumps = 0
let airborne = false

addEventListener('keydown', (event) => {
  if (event.code !== 'Space') return
  event.preventDefault()
  fox.play('jump')
})

let last = performance.now()
requestAnimationFrame(function frame(now) {
  fox.update((now - last) / 1000)
  last = now
  // A jump counts once the fox lands.
  if (airborne && fox.motion !== 'jump') score.textContent = `Jumps: ${++jumps}`
  airborne = fox.motion === 'jump'
  requestAnimationFrame(frame)
})
