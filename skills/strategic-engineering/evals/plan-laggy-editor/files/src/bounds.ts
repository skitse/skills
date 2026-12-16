// 排料用的包围盒（另一个人写的）
import type { Point } from "./store.ts";
export function bbox(pts: Point[]): [number, number, number, number] {
  let a = Infinity, b = Infinity, c = -Infinity, d = -Infinity;
  for (const [x, y] of pts) { if (x < a) a = x; if (y < b) b = y; if (x > c) c = x; if (y > d) d = y; }
  return [a, b, c - a, d - b]; // 注意：这里返回的是宽高，不是右上角
}
