/**
 * 生成 PWA 图标（纯 Node，无第三方依赖）。
 * 图案：工业深蓝底 + 白色雷达环 + 橙色扫描线 + 绿色信号点。
 * 运行：node scripts/gen-icons.mjs
 */
import { deflateSync } from 'node:zlib'
import { writeFileSync, mkdirSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const root = join(dirname(fileURLToPath(import.meta.url)), '..')
mkdirSync(join(root, 'public'), { recursive: true })

const CRC_TABLE = (() => {
  const t = new Uint32Array(256)
  for (let n = 0; n < 256; n++) {
    let c = n
    for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1
    t[n] = c >>> 0
  }
  return t
})()
function crc32(buf) {
  let c = 0xffffffff
  for (const b of buf) c = CRC_TABLE[(c ^ b) & 0xff] ^ (c >>> 8)
  return (c ^ 0xffffffff) >>> 0
}
function chunk(type, data) {
  const len = Buffer.alloc(4)
  len.writeUInt32BE(data.length)
  const body = Buffer.concat([Buffer.from(type, 'ascii'), data])
  const crc = Buffer.alloc(4)
  crc.writeUInt32BE(crc32(body))
  return Buffer.concat([len, body, crc])
}
function encodePng(size, rgba) {
  const ihdr = Buffer.alloc(13)
  ihdr.writeUInt32BE(size, 0)
  ihdr.writeUInt32BE(size, 4)
  ihdr[8] = 8; ihdr[9] = 6
  const stride = size * 4
  const raw = Buffer.alloc((stride + 1) * size)
  for (let y = 0; y < size; y++) {
    raw[y * (stride + 1)] = 0
    rgba.copy(raw, y * (stride + 1) + 1, y * stride, (y + 1) * stride)
  }
  return Buffer.concat([
    Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]),
    chunk('IHDR', ihdr),
    chunk('IDAT', deflateSync(raw, { level: 9 })),
    chunk('IEND', Buffer.alloc(0))
  ])
}

function draw(size) {
  const buf = Buffer.alloc(size * size * 4)
  const cx = size / 2, cy = size / 2
  const rings = [0.18, 0.30, 0.42].map(f => size * f)
  const ringW = size * 0.022
  const dotR = size * 0.045
  const dots = [
    { x: cx + size * 0.20, y: cy - size * 0.22 },
    { x: cx - size * 0.26, y: cy + size * 0.10 },
    { x: cx + size * 0.08, y: cy + size * 0.30 }
  ]
  const sweepAngle = -Math.PI / 4 // 45°扫描线
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const i = (y * size + x) * 4
      // 深蓝底（轻微纵向渐变 #16395a -> #0a1a30）
      const t = y / size
      let r = 0x16 + (0x0a - 0x16) * t
      let g = 0x39 + (0x1a - 0x39) * t
      let b = 0x5a + (0x30 - 0x5a) * t
      const dx = x + 0.5 - cx, dy = y + 0.5 - cy
      const dist = Math.sqrt(dx * dx + dy * dy)
      // 白色雷达环
      if (rings.some(rr => Math.abs(dist - rr) <= ringW / 2)) { r = 235; g = 242; b = 250 }
      // 橙色扫描线（从中心出发的射线）
      const ang = Math.atan2(dy, dx)
      const angDiff = Math.abs(Math.atan2(Math.sin(ang - sweepAngle), Math.cos(ang - sweepAngle)))
      if (dist <= rings[2] + ringW && angDiff * Math.max(dist, 1) <= size * 0.018) { r = 0xea; g = 0x58; b = 0x0c }
      // 中心点（橙）
      if (dist <= size * 0.035) { r = 0xea; g = 0x58; b = 0x0c }
      // 绿色信号点
      for (const d of dots) {
        const ddx = x + 0.5 - d.x, ddy = y + 0.5 - d.y
        if (ddx * ddx + ddy * ddy <= dotR * dotR) { r = 0x22; g = 0xc5; b = 0x5e }
      }
      buf[i] = Math.round(r); buf[i + 1] = Math.round(g); buf[i + 2] = Math.round(b); buf[i + 3] = 255
    }
  }
  return encodePng(size, buf)
}

for (const s of [192, 512]) {
  const out = join(root, 'public', `icon-${s}.png`)
  writeFileSync(out, draw(s))
  console.log('generated', out)
}