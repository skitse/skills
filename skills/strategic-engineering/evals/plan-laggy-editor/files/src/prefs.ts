// 设置和用户自己存的纸样模板
import type { Piece } from "./store.ts";
export function saveTemplate(t: Piece) {
  try {
    const list: Piece[] = JSON.parse(localStorage.getItem("templates") ?? "[]");
    list.push(t);
    localStorage.setItem("templates", JSON.stringify(list));
  } catch {}
}
export const templates = (): Piece[] => { try { return JSON.parse(localStorage.getItem("templates") ?? "[]"); } catch { return []; } };
export function setUnit(u: "mm" | "cm") { localStorage.setItem("unit", u); }
export const unit = () => (localStorage.getItem("unit") as "mm" | "cm") ?? "mm";
