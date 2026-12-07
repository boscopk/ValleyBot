import { HelpCircle, Puzzle, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { useChat } from "@/contexts/ChatContext";
import { MOD_BY_KEY, MODS, type ModKey } from "@/lib/mods";
import { cn } from "@/lib/utils";

const chip =
  "inline-flex h-7 items-center gap-1 rounded-full border-2 px-2 text-xs font-medium transition-smooth sm:h-8 sm:px-3 sm:text-sm " +
  "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/40";
const chipOn = "border-primary bg-primary text-primary-foreground shadow-soft";
const chipOff = "border-wood-dark/30 bg-card/90 text-foreground hover:border-primary/50";

/**
 * "Meu jogo": quais mods a pessoa joga. Fica logo acima da caixa de mensagem.
 * Jogo base = nenhum mod; os mods somam (dá pra ligar os dois).
 */
export function ModSelector() {
  const { mods, setMods } = useChat();
  const toggle = (key: ModKey) =>
    setMods(mods.includes(key) ? mods.filter((m) => m !== key) : [...mods, key]);

  return (
    <div className="flex flex-wrap items-center gap-1 px-1 sm:gap-2" role="group" aria-label="Meu jogo">
      <Popover>
        <PopoverTrigger asChild>
          {/* o próprio rótulo abre a explicação: no celular não sobra espaço
              pra um "?" separado sem quebrar a linha */}
          <button
            type="button"
            className="mr-0.5 inline-flex h-7 items-center gap-1 rounded-full text-[11px] font-semibold uppercase text-muted-foreground hover:text-primary sm:h-8 sm:text-xs sm:tracking-wide"
            aria-label="Meu jogo: o que é?"
          >
            Meu jogo
            <HelpCircle className="h-3.5 w-3.5" />
          </button>
        </PopoverTrigger>
        <PopoverContent className="w-80 max-w-[calc(100vw-2rem)] space-y-2 text-sm" align="start">
          <p className="font-semibold">Joga com mods?</p>
          <p className="text-muted-foreground">
            Marque os que você usa e o ValleyBot passa a buscar também na wiki de cada mod
            (em inglês) — a resposta continua em português. Sem nenhum marcado, ele fala só
            do jogo base.
          </p>
          <ul className="space-y-1.5">
            {MODS.map((m) => (
              <li key={m.key}>
                <span className="font-medium">{m.name}</span>
                <span className="text-muted-foreground"> — {m.blurb}</span>
              </li>
            ))}
          </ul>
          <p className="text-xs text-muted-foreground">
            A escolha fica salva na conversa e vale pras próximas.
          </p>
        </PopoverContent>
      </Popover>
      <button
        type="button"
        aria-pressed={mods.length === 0}
        onClick={() => setMods([])}
        className={cn(chip, mods.length === 0 ? chipOn : chipOff)}
      >
        {/* "Base" no celular: com "Jogo base" a fileira quebra em duas linhas */}
        <span className="sm:hidden">Base</span>
        <span className="hidden sm:inline">Jogo base</span>
      </button>
      {MODS.map((m) => {
        const on = mods.includes(m.key);
        return (
          <button
            key={m.key}
            type="button"
            aria-pressed={on}
            title={m.name}
            onClick={() => toggle(m.key)}
            className={cn(chip, on ? chipOn : chipOff)}
          >
            + {m.label}
          </button>
        );
      })}
    </div>
  );
}

/** "Essa pergunta parece ser do SVE — ligar?" depois de uma resposta. */
export function ModSuggestionBanner() {
  const { modSuggestion, acceptModSuggestion, dismissModSuggestion } = useChat();
  if (!modSuggestion.length) return null;
  const names = modSuggestion.map((m) => MOD_BY_KEY[m].name).join(" e ");
  const labels = modSuggestion.map((m) => MOD_BY_KEY[m].label).join(" e o ");

  return (
    <div
      role="status"
      className="flex flex-col gap-2 rounded-2xl border-2 border-primary/30 bg-card/95 px-4 py-3 text-sm shadow-soft sm:flex-row sm:items-center"
    >
      <Puzzle className="hidden h-5 w-5 shrink-0 text-primary sm:block" />
      <p className="flex-1 leading-snug">
        Essa pergunta parece ser do mod <span className="font-semibold">{names}</span>. Você
        joga com ele?
      </p>
      <div className="flex gap-2">
        <Button size="sm" className="rounded-full" onClick={acceptModSuggestion}>
          Ligar o {labels} nesta conversa
        </Button>
        <Button
          size="sm"
          variant="ghost"
          className="rounded-full"
          onClick={dismissModSuggestion}
          aria-label="Agora não"
        >
          <X className="h-4 w-4 sm:hidden" />
          <span className="hidden sm:inline">Agora não</span>
        </Button>
      </div>
    </div>
  );
}
