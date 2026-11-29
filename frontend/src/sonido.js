
let contexto = null
function audio() {
  if (!contexto) {
    const Ctx = window.AudioContext || window.webkitAudioContext
    if (!Ctx) return null
    contexto = new Ctx()
  }
  if (contexto.state === 'suspended') contexto.resume()
  return contexto
}

const ESCALA = [0, 2, 4, 7, 9]
const DO4 = 261.63
const frecuencia = (grado) => {
  const octava = Math.floor(grado / ESCALA.length)
  const nota = ESCALA[((grado % ESCALA.length) + ESCALA.length) % ESCALA.length] + 12 * octava
  return DO4 * Math.pow(2, nota / 12)
}

function toque(hz, { volumen = 0.12, duracion = 0.45, retraso = 0 } = {}) {
  const ctx = audio()
  if (!ctx) return
  const t = ctx.currentTime + retraso
  const salida = ctx.createGain()
  salida.gain.setValueAtTime(0.0001, t)
  salida.gain.exponentialRampToValueAtTime(volumen, t + 0.008)
  salida.gain.exponentialRampToValueAtTime(0.0001, t + duracion)
  salida.connect(ctx.destination)

  const base = ctx.createOscillator()
  base.type = 'sine'
  base.frequency.value = hz
  base.connect(salida)

  const brillo = ctx.createGain()
  brillo.gain.setValueAtTime(0.5, t)
  brillo.gain.exponentialRampToValueAtTime(0.0001, t + 0.09)
  brillo.connect(salida)
  const armonico = ctx.createOscillator()
  armonico.type = 'sine'
  armonico.frequency.value = hz * 4
  armonico.connect(brillo)

  base.start(t)
  armonico.start(t)
  base.stop(t + duracion + 0.05)
  armonico.stop(t + duracion + 0.05)
}

export function sonarVisita(tipo, indice, inicio) {
  if (inicio) {
    toque(frecuencia(tipo === 'bfs' ? -5 : 5), { volumen: 0.16, duracion: 0.8 })
    return
  }
  const paso = indice % 11
  const grado = tipo === 'bfs' ? paso : 10 - paso
  toque(frecuencia(grado))
}

export function sonarFin() {
  ;[0, 2, 4, 5].forEach((g, i) => toque(frecuencia(g), { volumen: 0.1, duracion: 0.9, retraso: i * 0.09 }))
}
