import { applyStroke, SIZE, type Doc } from "./paint.ts";
let doc: Doc = { strokes: [] };
for (let k = 0; k < 20; k += 1) {
  const y = 100 + k * 90, pts: [number, number][] = Array.from({ length: 160 }, (_, i) => [60 + i * 12, y + Math.sin(i / 5) * 60]);
  const t = performance.now();
  doc = applyStroke(doc, { pts, r: 22, color: [20, 20, 20] }).doc;
  console.log(`第 ${k + 1} 笔：${(performance.now() - t).toFixed(0)} ms`);
}
