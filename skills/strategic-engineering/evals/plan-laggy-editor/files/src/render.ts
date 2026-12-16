// 画布渲染：工程一变就全部重画。为了快一点，给每片纸样的路径加了缓存。
import { getProject, onChange } from "./store.ts";
import { boundsOf } from "./geometry.ts";

const pathCache = new Map<string, Path2D>(); // 键是整片纸样的 JSON
let lastFit: { scale: number } | null = null; // 上一次的缩放，省得重算

export function draw(ctx: CanvasRenderingContext2D) {
  const p = getProject();
  ctx.clearRect(0, 0, ctx.canvas.width, ctx.canvas.height);
  // 适配画布：所有纸样的所有点一起求范围
  const all = p.pieces.flatMap((pc) => pc.points);
  const xs = all.map((q) => q[0]), ys = all.map((q) => q[1]);
  const w = Math.max(...xs) - Math.min(...xs), h = Math.max(...ys) - Math.min(...ys);
  lastFit = { scale: Math.min(ctx.canvas.width / w, ctx.canvas.height / h) };
  for (const pc of p.pieces) {
    const key = JSON.stringify(pc);
    let path = pathCache.get(key);
    if (!path) { path = new Path2D(); pc.points.forEach((q, i) => (i ? path!.lineTo(q[0], q[1]) : path!.moveTo(q[0], q[1]))); path.closePath(); pathCache.set(key, path); }
    ctx.save(); ctx.scale(lastFit.scale, lastFit.scale); ctx.stroke(path); ctx.restore();
    const b = boundsOf(pc.points);
    ctx.fillText(pc.name, b.x0 * lastFit.scale, b.y0 * lastFit.scale);
  }
}
export const watch = (ctx: CanvasRenderingContext2D) => onChange(() => draw(ctx));
