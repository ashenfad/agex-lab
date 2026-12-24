const SVG = 'http://www.w3.org/2000/svg'

function shape(tag, attributes, parent) {
  const el = document.createElementNS(SVG, tag)
  for (const [key, value] of Object.entries(attributes)) el.setAttribute(key, value)
  parent?.append(el)
  return el
}

/** A character's parts, and `pose`, which places them. The ground is y = 0. */
export function draw(model, palette, size) {
  const el = shape('svg', { viewBox: '-60 -115 120 120', width: size, height: size })
  const body = shape('g', {}, el)
  const limbs = model.limbs.map(([x, y, length]) =>
    ({ x, y, el: shape('line', { x1: x, y1: y, x2: x, y2: y + length, stroke: palette.limb, 'stroke-width': 7, 'stroke-linecap': 'round' }, body) }))
  for (const [tag, color, attributes] of model.parts) shape(tag, { fill: palette[color], ...attributes }, body)
  return {
    el,
    pose({ lift = 0, tilt = 0, limbs: angles = [] }) {
      body.setAttribute('transform', `translate(0 ${-lift}) rotate(${tilt} 0 -30)`)
      limbs.forEach((limb, i) => limb.el.setAttribute('transform', `rotate(${angles[i] ?? 0} ${limb.x} ${limb.y})`))
    },
  }
}
