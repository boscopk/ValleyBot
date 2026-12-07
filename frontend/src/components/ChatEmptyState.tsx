import { useMemo, type ReactNode } from "react";
import {
  Sprout,
  Heart,
  Pickaxe,
  Coins,
  Fish,
  PartyPopper,
  Wheat,
  Gift,
  Gem,
  Home,
  Calculator,
  type LucideIcon,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { useSuggestions } from "@/hooks/useChat";
import { useChat } from "@/contexts/ChatContext";
import { MOD_SUGGESTIONS } from "@/lib/mods";
import junimo from "@/assets/junimo.png";

interface Suggestion {
  icon: LucideIcon;
  label: string;
  accent: "primary" | "accent" | "berry";
  /** Etiqueta pequena no card (ex.: "Calculadora"). */
  tag?: string;
}

// Card fixo da calculadora de lucro (jogo base): é o jeito mais direto de
// mostrar que ela existe. A estação é sorteada pra variar a cada conversa nova.
const CALC_SEASONS = ["na primavera", "no verão", "no outono"];

function calcSuggestion(): Suggestion {
  const season = CALC_SEASONS[Math.floor(Math.random() * CALC_SEASONS.length)];
  return {
    icon: Calculator,
    label: `Qual plantação dá mais lucro ${season}?`,
    accent: "primary",
    tag: "Calculadora",
  };
}

// Fallback local — só usado se GET /chat/suggestions falhar (rede, etc), pra
// tela nunca ficar sem sugestão nenhuma. Pool maior do que o exibido de uma
// vez, sorteamos 4 a cada conversa nova.
const SUGGESTION_POOL: Suggestion[] = [
  { icon: Sprout, label: "Quais os melhores cultivos para o verão?", accent: "primary" },
  { icon: Heart, label: "Quais presentes a Abigail mais gosta?", accent: "berry" },
  { icon: Pickaxe, label: "Como descer mais rápido na mina?", accent: "accent" },
  { icon: Coins, label: "Como maximizar o lucro no primeiro ano?", accent: "primary" },
  { icon: Fish, label: "Qual a melhor isca pra pescar no inverno?", accent: "accent" },
  { icon: PartyPopper, label: "Quando é o Festival da Lua do Verão?", accent: "berry" },
  { icon: Wheat, label: "Como recuperar energia mais rápido?", accent: "primary" },
  { icon: Gift, label: "Qual o presente favorito do Sebastian?", accent: "berry" },
  { icon: Gem, label: "Onde encontro rubis na mina?", accent: "accent" },
  { icon: Home, label: "Vale a pena melhorar a casa logo no início?", accent: "primary" },
];

const HEADINGS: Array<{ title: string; subtitle: string }> = [
  {
    title: "Como posso ajudar no vale hoje?",
    subtitle: "Pergunte sobre cultivo, pesca, relacionamentos, mineração e mais.",
  },
  {
    title: "Pronto pra cuidar da fazenda?",
    subtitle: "Posso ajudar com plantio, criação de animais, dinheiro e muito mais.",
  },
  {
    title: "O que você quer saber sobre o vale?",
    subtitle: "Festivais, personagens, mineração, pesca — é só perguntar.",
  },
  {
    title: "Em que posso ajudar hoje?",
    subtitle: "Dicas de cultivo, presentes, mineração, pesca e mais.",
  },
];

// O back só manda o texto da pergunta (suggestions[0..3]) — ícone e cor vêm
// daqui, associados por posição, não por conteúdo.
const ICONS: Array<{ icon: LucideIcon; accent: Suggestion["accent"] }> = [
  { icon: Gift, accent: "berry" },
  { icon: Coins, accent: "primary" },
  { icon: Gem, accent: "accent" },
  { icon: Fish, accent: "accent" },
];

const accentClasses: Record<Suggestion["accent"], string> = {
  primary: "bg-primary/10 text-primary",
  accent: "bg-harvest/10 text-harvest",
  berry: "bg-berry/10 text-berry",
};

function shuffle<T>(items: T[]): T[] {
  const copy = [...items];
  for (let i = copy.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [copy[i], copy[j]] = [copy[j], copy[i]];
  }
  return copy;
}

interface ChatEmptyStateProps {
  onPick: (message: string) => void;
  /** O input de mensagem em si — fica logo abaixo da saudação, no meio da
      tela, igual a landing de novo chat do Claude (em vez de preso no rodapé,
      como antes). Some daqui e aparece ancorado embaixo assim que a
      conversa começa (ver StardewChat). */
  children: ReactNode;
}

export function ChatEmptyState({ onPick, children }: ChatEmptyStateProps) {
  // Sorteado uma vez por montagem (ou seja, a cada conversa nova que volta
  // pro estado vazio) — não re-sorteia a cada re-render da mesma tela.
  const heading = useMemo(
    () => HEADINGS[Math.floor(Math.random() * HEADINGS.length)],
    [],
  );
  const fallback = useMemo(() => shuffle(SUGGESTION_POOL).slice(0, 3), []);
  const calc = useMemo(() => calcSuggestion(), []);
  const { data } = useSuggestions();
  const { mods } = useChat();

  const suggestions: Suggestion[] = useMemo(() => {
    // Com mod ligado, as sugestões são do mod (o pool do back é do jogo base):
    // um mod = 4 dele; os dois = 2 de cada.
    if (mods.length) {
      const perMod = mods.length > 1 ? 2 : 4;
      const picked = mods.flatMap((m) => MOD_SUGGESTIONS[m].slice(0, perMod));
      return picked.map((label, i) => ({ label, ...ICONS[i % ICONS.length] }));
    }
    const remote = data?.suggestions;
    const rest = remote?.length
      ? remote.slice(0, 3).map((label, i) => ({ label, ...ICONS[i % ICONS.length] }))
      : fallback;
    return [calc, ...rest];
  }, [data, fallback, mods, calc]);

  return (
    <div className="flex flex-1 -translate-y-12 flex-col items-center justify-center gap-7 px-4 py-12 text-center">
      <div className="flex h-24 w-24 items-center justify-center rounded-full bg-card shadow-glow">
        <img src={junimo} alt="" className="h-16 w-16 object-contain animate-bounce-soft" />
      </div>

      <div className="space-y-3">
        <h2 className="scroll-title mx-3 px-8 py-3 font-display text-2xl font-semibold sm:text-3xl">
          {heading.title}
        </h2>
        <p className="text-base text-muted-foreground">{heading.subtitle}</p>
      </div>

      <div className="w-full max-w-2xl">{children}</div>

      <div className="grid w-full max-w-2xl grid-cols-1 gap-3 sm:grid-cols-2">
        {suggestions.map(({ icon: Icon, label, accent, tag }) => (
          <button
            key={label}
            type="button"
            onClick={() => onPick(label)}
            className="flex items-center gap-4 rounded-2xl border-wood-bevel bg-card px-5 py-4 text-left text-base text-foreground shadow-soft transition-smooth hover:-translate-y-0.5 hover:shadow-glow"
          >
            <span
              className={cn(
                "flex h-10 w-10 shrink-0 items-center justify-center rounded-full",
                accentClasses[accent],
              )}
            >
              <Icon className="h-5 w-5" />
            </span>
            <span className="leading-snug">
              {tag && (
                <span className="mb-1 block text-xs font-semibold uppercase tracking-wide text-primary">
                  {tag}
                </span>
              )}
              {label}
            </span>
          </button>
        ))}
      </div>
    </div>
  );
}
