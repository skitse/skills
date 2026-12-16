// 工程状态。每次改动都整份复制一份存进撤消栈。
export type Point = [number, number];
export interface Piece { id: string; name: string; points: Point[] }
export interface Project { pieces: Piece[]; settings: { unit: "mm" | "cm" } }

let project: Project = { pieces: [], settings: { unit: "mm" } };
const undo: Project[] = [];
const listeners: (() => void)[] = [];

export const getProject = () => project;
export function commit(next: Project) {
  undo.push(JSON.parse(JSON.stringify(project))); // 深拷贝一份，撤消用
  if (undo.length > 100) undo.shift();
  project = next;
  listeners.forEach((f) => f());
}
export function undoLast() { const p = undo.pop(); if (p) { project = p; listeners.forEach((f) => f()); } }
export const onChange = (f: () => void) => listeners.push(f);

// 拖动一个点：每次鼠标移动都提交一次
export function movePoint(pieceId: string, index: number, to: Point) {
  const next: Project = JSON.parse(JSON.stringify(project));
  const pc = next.pieces.find((p) => p.id === pieceId)!;
  pc.points[index] = to;
  commit(next);
}
