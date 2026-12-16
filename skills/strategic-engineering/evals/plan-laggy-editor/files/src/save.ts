// 自动保存：每次改动后 1 秒存一次整份工程。
import { writeFileSync } from "node:fs";
import { getProject, onChange } from "./store.ts";
let timer: ReturnType<typeof setTimeout> | undefined;
export function autosave(path: string) {
  onChange(() => {
    clearTimeout(timer);
    timer = setTimeout(() => {
      try { writeFileSync(path, JSON.stringify(getProject(), null, 2)); } catch {}
    }, 1000);
  });
}
