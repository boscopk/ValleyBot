import { Sprout, Heart, Pickaxe, Coins, type LucideIcon } from "lucide-react";
import { cn } from "@/lib/utils";
import junimo from "@/assets/junimo.png";

interface Suggestion {
  icon: LucideIcon;
  label: string;
  accent: "primary" | "accent" | "berry";
}

const SUGGESTIONS: Suggestion[] = [
  {
    icon: Sprout,
    label: "Quais os melhores cultivos para o verão?",
    accent: "primary",
  },
  {
    icon: Heart,
    label: "Quais presentes a Abigail mais gosta?",
    accent: "berry",
  },
  {
    icon: Pickaxe,
    label: "Como descer mais rápido na mina?",
    accent: "accent",
  },
  {
    icon: Coins,
    label: "Como maximizar o lucro no primeiro ano?",
    accent: "primary",
  },
];

const accentClasses: Record<Suggestion["accent"], string> = {
  primary: "bg-primary/10 text-primary",
  accent: "bg-harvest/10 text-harvest",
  berry: "bg-berry/10 text-berry",
};

interface ChatEmptyStateProps {
  onPick: (message: string) => void;
}

export function ChatEmptyState({ onPick }: ChatEmptyStateProps) {
  return (
    <div className="flex flex-1 flex-col items-center justify-center gap-6 px-4 py-12 text-center">
      <div className="flex h-20 w-20 items-center justify-center rounded-full bg-card shadow-glow">
        <img src={junimo} alt="" className="h-14 w-14 object-contain animate-bounce-soft" />
      </div>

      <div className="space-y-1.5">
        <h2 className="font-display text-2xl font-semibold text-foreground">
          Como posso ajudar no vale hoje?
        </h2>
        <p className="text-sm text-muted-foreground">
          Pergunte sobre cultivo, pesca, relacionamentos, mineração e mais.
        </p>
      </div>

      <div className="grid w-full max-w-lg grid-cols-1 gap-2.5 sm:grid-cols-2">
        {SUGGESTIONS.map(({ icon: Icon, label, accent }) => (
          <button
            key={label}
            type="button"
            onClick={() => onPick(label)}
            className="flex items-center gap-3 rounded-2xl border border-border/60 bg-card/80 px-4 py-3 text-left text-sm text-foreground shadow-soft transition-smooth hover:-translate-y-0.5 hover:border-primary/40 hover:bg-card hover:shadow-glow"
          >
            <span
              className={cn(
                "flex h-8 w-8 shrink-0 items-center justify-center rounded-full",
                accentClasses[accent],
              )}
            >
              <Icon className="h-4 w-4" />
            </span>
            <span className="leading-snug">{label}</span>
          </button>
        ))}
      </div>
    </div>
  );
}
