import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import type { ReactNode } from 'react';
import { useLocation } from 'react-router-dom';
import ReactMarkdown, { type Components } from 'react-markdown';
import { Sparkles, Sprout } from 'lucide-react';

import junimo from '@/assets/junimo.png';

import { Button } from '@/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { useAuthDialog } from '@/contexts/AuthDialogContext';
import {
  LATEST_RELEASE_ID,
  loadSeenRelease,
  markReleaseSeen,
  RELEASES,
} from '@/lib/releaseNotes';

interface WhatsNewValue {
  /** Tem novidade que a pessoa ainda não viu (bolinha no menu). */
  unseen: boolean;
  openWhatsNew: () => void;
}

const WhatsNewContext = createContext<WhatsNewValue | undefined>(undefined);

// Itens das novidades têm **negrito**/*itálico*: sem <p> em volta (quebraria o <li>).
const inline: Components = {
  p: ({ children }) => <>{children}</>,
};

// Abre sozinho só nas telas de chat — não em login, perfil, admin...
const isChatPath = (path: string) => path === '/' || path.startsWith('/chat/');

/**
 * Pop-up "Novidades": abre sozinho uma vez por novidade (lib/releaseNotes),
 * um pouco depois de a pessoa entrar no chat — no celular quase ninguém abre o
 * menu lateral, então só o item "Novidades" lá não bastaria. Depois de fechado
 * não volta; dá pra rever pelo menu.
 */
export function WhatsNewProvider({ children }: { children: ReactNode }) {
  const [open, setOpen] = useState(false);
  const [seen, setSeen] = useState<string | null>(() => loadSeenRelease());
  const { pathname } = useLocation();
  const { isAuthDialogOpen } = useAuthDialog();
  const unseen = !!LATEST_RELEASE_ID && seen !== LATEST_RELEASE_ID;

  useEffect(() => {
    if (!unseen || open || isAuthDialogOpen || !isChatPath(pathname)) return;
    // um respiro depois de a página aparecer, pra não pular na cara na hora
    const t = setTimeout(() => setOpen(true), 1200);
    return () => clearTimeout(t);
  }, [unseen, open, isAuthDialogOpen, pathname]);

  const onOpenChange = useCallback((next: boolean) => {
    setOpen(next);
    if (!next) {
      markReleaseSeen();
      setSeen(LATEST_RELEASE_ID);
    }
  }, []);

  const openWhatsNew = useCallback(() => setOpen(true), []);
  const value = useMemo(() => ({ unseen, openWhatsNew }), [unseen, openWhatsNew]);

  return (
    <WhatsNewContext.Provider value={value}>
      {children}
      <Dialog open={open} onOpenChange={onOpenChange}>
        {/* Mesmo visual "cottage" do resto: papel, borda de madeira e a placa
            de madeira do título (a mesma da tela inicial). */}
        <DialogContent className="max-w-xl border-wood-bevel bg-card texture-paper">
          <DialogHeader className="items-center space-y-3 text-center">
            <div className="flex h-16 w-16 items-center justify-center rounded-full bg-card shadow-glow">
              <img src={junimo} alt="" className="h-11 w-11 object-contain animate-bounce-soft" />
            </div>
            <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-primary">
              <Sparkles className="h-3.5 w-3.5" />
              Novidades do ValleyBot
            </div>
            <DialogTitle className="scroll-title mx-3 px-7 py-2 font-display text-xl font-semibold sm:text-2xl">
              {RELEASES[0]?.title}
            </DialogTitle>
            {RELEASES[0]?.intro && (
              <DialogDescription className="text-base text-muted-foreground">
                {RELEASES[0].intro}
              </DialogDescription>
            )}
          </DialogHeader>

          <div className="space-y-6">
            {RELEASES.map((r, i) => (
              <section key={r.id} className="space-y-4">
                {i > 0 && (
                  <h3 className="border-t pt-4 font-display text-lg font-semibold">{r.title}</h3>
                )}
                {r.sections.map((s) => (
                  <div
                    key={s.title ?? s.items[0]}
                    className="space-y-2.5 rounded-2xl border-2 border-wood-dark/20 bg-card/80 p-4 shadow-soft"
                  >
                    {s.title && (
                      <h4 className="font-display text-base font-semibold text-wood-ink">{s.title}</h4>
                    )}
                    <ul className="space-y-2 text-sm leading-relaxed text-foreground/90">
                      {s.items.map((item) => (
                        <li key={item} className="flex gap-2.5">
                          <Sprout className="mt-0.5 h-4 w-4 shrink-0 text-primary" aria-hidden />
                          <span>
                            <ReactMarkdown components={inline}>{item}</ReactMarkdown>
                          </span>
                        </li>
                      ))}
                    </ul>
                  </div>
                ))}
                <p className="text-xs text-muted-foreground">
                  {r.date}
                  {r.footer ? ` · ${r.footer}` : ''}
                </p>
              </section>
            ))}
          </div>

          <DialogFooter className="sm:justify-center">
            <Button
              className="rounded-full bg-gradient-farm px-8 hover:shadow-glow transition-smooth"
              onClick={() => onOpenChange(false)}
            >
              Entendi!
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </WhatsNewContext.Provider>
  );
}

export function useWhatsNew() {
  const ctx = useContext(WhatsNewContext);
  if (!ctx) throw new Error('useWhatsNew deve ser usado dentro de WhatsNewProvider');
  return ctx;
}
