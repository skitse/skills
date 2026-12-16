// 画笔：贴图由全部笔画算出来。每画一笔，从白纸开始把所有笔画重画一遍，再压成 PNG 交给界面显示。
import { deflateSync } from "node:zlib";

export const SIZE = 2048;
export interface Stroke { pts: [number, number][]; r: number; color: [number, number, number] }
export interface Doc { strokes: Stroke[] }

/** 布料的底图（真实工程里是读进来的照片）：有纹理，不是一张白纸。 */
export const BASE = (() => {
  const px = new Uint8Array(SIZE * SIZE * 3);
  let r = 12345;
  for (let i = 0; i < px.length; i += 3) {
    r = (r * 1103515245 + 12345) & 0x7fffffff;
    const n = (r >> 16) & 63, x = (i / 3) % SIZE, y = Math.floor(i / 3 / SIZE);
    px[i] = 180 + n + ((x >> 4) & 7); px[i + 1] = 150 + (n >> 1) + ((y >> 5) & 15); px[i + 2] = 120 + (n >> 2);
  }
  return px;
})();

function paintAll(doc: Doc): Uint8Array {
  const px = BASE.slice();
  for (const s of doc.strokes) {
    for (let i = 1; i < s.pts.length; i += 1) {
      const [ax, ay] = s.pts[i - 1]!, [bx, by] = s.pts[i]!;
      const x0 = Math.max(0, Math.floor(Math.min(ax, bx) - s.r)), x1 = Math.min(SIZE - 1, Math.ceil(Math.max(ax, bx) + s.r));
      const y0 = Math.max(0, Math.floor(Math.min(ay, by) - s.r)), y1 = Math.min(SIZE - 1, Math.ceil(Math.max(ay, by) + s.r));
      const dx = bx - ax, dy = by - ay, L = dx * dx + dy * dy || 1;
      for (let y = y0; y <= y1; y += 1) for (let x = x0; x <= x1; x += 1) {
        const t = Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / L));
        const ex = ax + t * dx - x, ey = ay + t * dy - y;
        if (ex * ex + ey * ey <= s.r * s.r) { const o = 3 * (y * SIZE + x); px[o] = s.color[0]; px[o + 1] = s.color[1]; px[o + 2] = s.color[2]; }
      }
    }
  }
  return px;
}

function png(px: Uint8Array): Uint8Array {
  // 只做了压缩这一步，用来代表“编码成 PNG”的开销
  const raw = new Uint8Array((3 * SIZE + 1) * SIZE);
  for (let y = 0; y < SIZE; y += 1) raw.set(px.subarray(3 * SIZE * y, 3 * SIZE * (y + 1)), y * (3 * SIZE + 1) + 1);
  return deflateSync(raw, { level: 6 });
}

/** 加一笔，返回新的工程和界面要显示的贴图。 */
export function applyStroke(doc: Doc, s: Stroke): { doc: Doc; picture: Uint8Array } {
  const next = { strokes: [...doc.strokes, s] };
  return { doc: next, picture: png(paintAll(next)) };
}
