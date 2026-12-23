const swing = (t, speed, by) => Math.sin(t * speed) * by

export const MODELS = {
  fox: {
    rest: 'run',
    limbs: [[-20, -20, 18], [-12, -20, 18], [14, -20, 18], [22, -20, 18]],
    parts: [
      ['ellipse', 'fur', { cx: 0, cy: -28, rx: 30, ry: 13 }],
      ['path', 'fur', { d: 'M-26 -30 Q-52 -52 -56 -30 Q-46 -22 -26 -26 Z' }],
      ['circle', 'fur', { cx: 32, cy: -42, r: 12 }],
      ['path', 'fur', { d: 'M24 -50 L27 -66 L34 -53 Z M34 -53 L41 -65 L42 -48 Z' }],
      ['path', 'light', { d: 'M38 -42 L52 -37 L38 -33 Z' }],
      ['circle', 'dark', { cx: 36, cy: -44, r: 2 }],
    ],
    motions: {
      run: { at: (t) => ({ lift: Math.abs(swing(t, 12, 4)), limbs: [swing(t, 12, 35), swing(t, 12, -35), swing(t, 12, -35), swing(t, 12, 35)] }) },
      leap: { once: 0.8, at: (t) => ({ lift: Math.sin((t / 0.8) * Math.PI) * 45, tilt: -20 + t * 50, limbs: [40, 30, -40, -30] }) },
      sit: { at: (t) => ({ tilt: -25, limbs: [60, 60, 25, 25 + swing(t, 2, 3)] }) },
    },
  },
  knight: {
    rest: 'stand',
    limbs: [[-7, -30, 28], [7, -30, 28], [-14, -66, 24], [14, -66, 24]],
    parts: [
      ['rect', 'steel', { x: -14, y: -72, width: 28, height: 44, rx: 6 }],
      ['circle', 'steel', { cx: 0, cy: -84, r: 13 }],
      ['rect', 'dark', { x: -9, y: -88, width: 18, height: 4 }],
      ['path', 'plume', { d: 'M0 -96 Q-14 -114 -20 -100 Q-12 -98 -4 -94 Z' }],
    ],
    motions: {
      stand: { at: (t) => ({ limbs: [0, 0, swing(t, 2, 4), swing(t, 2, -4)] }) },
      wave: { at: (t) => ({ limbs: [0, 0, 0, -150 + swing(t, 9, 20)] }) },
    },
  },
}
