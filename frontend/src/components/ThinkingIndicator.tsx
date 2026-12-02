import { useEffect, useState } from "react";
import {
  Sprout,
  Pickaxe,
  Fish,
  Heart,
  CloudSun,
  Wheat,
  type LucideIcon,
} from "lucide-react";

interface Step {
  icon: LucideIcon;
  text: string;
}

interface ThinkingIndicatorProps {
  /** Junimo desta conversa — o mesmo avatar do ChatMessage, só balançando. */
  avatarSrc: string;
}

// Frases temáticas que revezam enquanto a resposta não chega — a ideia é o
// mesmo espírito do "thinking" do Gemini, só que com sotaque de Stardew.
const STEPS: Step[] = [
  { icon: Sprout, text: "Regando as plantações..." },
  { icon: Pickaxe, text: "Cavando fundo na mina..." },
  { icon: Fish, text: "Pescando uma resposta..." },
  { icon: Heart, text: "Perguntando pra Vovó Robin..." },
  { icon: Wheat, text: "Colhendo os dados..." },
  { icon: CloudSun, text: "Checando a previsão do vale..." },
];

const STEP_DURATION_MS = 2200;

export function ThinkingIndicator({ avatarSrc }: ThinkingIndicatorProps) {
  const [step, setStep] = useState(0);

  useEffect(() => {
    const id = setInterval(() => {
      setStep((s) => (s + 1) % STEPS.length);
    }, STEP_DURATION_MS);
    return () => clearInterval(id);
  }, []);

  const { icon: Icon, text } = STEPS[step];

  return (
    <div className="flex gap-3 mb-6" aria-live="polite">
      <div className="flex-shrink-0 w-8 h-8 rounded-full bg-card flex items-center justify-center shadow-soft">
        <img
          src={avatarSrc}
          alt=""
          className="h-6 w-6 object-contain animate-bounce-soft"
        />
      </div>
      <div className="bg-chat-bot text-chat-bot-foreground rounded-2xl rounded-bl-md px-4 py-3 shadow-soft border-wood-bevel">
        <span key={step} className="inline-flex items-center gap-1.5">
          <Icon className="h-3.5 w-3.5 shrink-0 text-muted-foreground animate-in fade-in zoom-in duration-300" />
          <span className="animate-in fade-in slide-in-from-bottom-1 duration-300 inline-block bg-clip-text text-sm text-transparent [background-size:200%_100%] animate-shimmer bg-gradient-to-r from-muted-foreground via-foreground to-muted-foreground">
            {text}
          </span>
        </span>
      </div>
    </div>
  );
}
