import { useCallback, useRef, useState } from "react";

const MIN_WIDTH = 220;
const MAX_WIDTH = 420;
// Arrastar abaixo da largura mínima ainda dá uma folga antes de fechar de
// vez — evita que um exagero pequeno no arraste feche o sidebar sem querer.
const COLLAPSE_THRESHOLD = 160;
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
 * Largura arrastável do sidebar.
 *
 * Importante: durante o arraste, a largura é escrita DIRETO no DOM
 * (`wrapperRef.current.style.setProperty`), sem passar por estado do React a
 * cada mousemove — é isso que deixava o resize lento (cada tick re-renderiza
 * a árvore inteira só por causa de uma variável CSS). O estado do React só é
 * atualizado uma vez, no mouseup, pra persistir em localStorage.
 */
export function useResizableSidebar() {
  const wrapperRef = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(readStoredWidth);

  const commitWidth = useCallback((next: number) => {
    setWidth(next);
    try {
      localStorage.setItem(STORAGE_KEY, String(next));
    } catch {
      // modo privado / storage bloqueado — tudo bem, só não persiste
    }
  }, []);

  /** `onCollapse` fecha o sidebar de vez — quem chama pega isso de useSidebar(). */
  const startResize = useCallback(
    (e: React.MouseEvent, onCollapse: () => void) => {
      e.preventDefault();
      const startX = e.clientX;
      const startWidth = width;
      let collapsed = false;

      const cleanup = () => {
        window.removeEventListener("mousemove", onMouseMove);
        window.removeEventListener("mouseup", onMouseUp);
      };

      const onMouseMove = (moveEvent: MouseEvent) => {
        const raw = startWidth + (moveEvent.clientX - startX);
        if (raw < COLLAPSE_THRESHOLD) {
          collapsed = true;
          cleanup();
          onCollapse();
          return;
        }
        wrapperRef.current?.style.setProperty("--sidebar-width", `${clamp(raw)}px`);
      };

      const onMouseUp = () => {
        cleanup();
        if (collapsed) return;
        const computed = wrapperRef.current
          ? parseFloat(
              getComputedStyle(wrapperRef.current).getPropertyValue("--sidebar-width"),
            )
          : NaN;
        commitWidth(clamp(Number.isFinite(computed) ? computed : startWidth));
      };

      window.addEventListener("mousemove", onMouseMove);
      window.addEventListener("mouseup", onMouseUp);
    },
    [width, commitWidth],
  );

  return { wrapperRef, width, startResize };
}
