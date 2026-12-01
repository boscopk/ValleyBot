import { useCallback, useState } from "react";

const MIN_WIDTH = 220;
const MAX_WIDTH = 420;
const DEFAULT_WIDTH = 256; // 16rem, mesmo padrão do componente Sidebar
const STORAGE_KEY = "valleybot:sidebar-width";

const clamp = (value: number) => Math.min(MAX_WIDTH, Math.max(MIN_WIDTH, value));

const readStoredWidth = (): number => {
  try {
    const stored = localStorage.getItem(STORAGE_KEY);
    const parsed = stored ? Number(stored) : NaN;
    return Number.isFinite(parsed) ? clamp(parsed) : DEFAULT_WIDTH;
  } catch {
    return DEFAULT_WIDTH;
  }
};

/**
 * Largura arrastável do sidebar. Guarda em localStorage (preferência deste
 * navegador, não precisa ir pro back). O componente Sidebar já lê a largura
 * de `--sidebar-width` (definida no SidebarProvider) — só precisamos
 * sobrescrever essa variável com o valor atual.
 */
export function useResizableSidebar() {
  const [width, setWidth] = useState(readStoredWidth);

  const startResize = useCallback(
    (e: React.MouseEvent) => {
      e.preventDefault();
      const startX = e.clientX;
      const startWidth = width;

      const onMouseMove = (moveEvent: MouseEvent) => {
        setWidth(clamp(startWidth + (moveEvent.clientX - startX)));
      };
      const onMouseUp = () => {
        window.removeEventListener("mousemove", onMouseMove);
        window.removeEventListener("mouseup", onMouseUp);
        setWidth((current) => {
          try {
            localStorage.setItem(STORAGE_KEY, String(current));
          } catch {
            // modo privado / storage bloqueado — tudo bem, só não persiste
          }
          return current;
        });
      };

      window.addEventListener("mousemove", onMouseMove);
      window.addEventListener("mouseup", onMouseUp);
    },
    [width],
  );

  return { width, startResize };
}
