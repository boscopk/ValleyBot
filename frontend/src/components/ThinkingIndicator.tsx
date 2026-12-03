import { useEffect, useState } from "react";
import {
  Hourglass,
  RefreshCw,
  WifiOff,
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
  /**
   * `slow`: passou de alguns segundos (servidor pode estar acordando);
   * `reconnecting`: não conseguiu falar com o servidor e está tentando de novo;
   * `retrying`: o servidor respondeu com erro temporário (IA/banco) e vai tentar de novo.
   * Nos dois, o texto diz o que está acontecendo em vez das frases do vale.
   */
  phase?: 'waiting' | 'slow' | 'reconnecting' | 'retrying' | 'idle';
}

const STATUS: Record<'slow' | 'reconnecting' | 'retrying', Step> = {
  slow: {
    icon: Hourglass,
    text: "Tá demorando mais que o normal — o servidor pode estar acordando, já já responde...",
  },
  reconnecting: {
    icon: WifiOff,
    text: "Sem conexão com o servidor (pode estar reiniciando), tentando de novo...",
  },
  retrying: {
    icon: RefreshCw,
    text: "Deu um problema temporário do nosso lado (IA ou banco), tentando de novo...",
  },
};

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

export function ThinkingIndicator({ avatarSrc, phase = 'waiting' }: ThinkingIndicatorProps) {
  const [step, setStep] = useState(0);

  useEffect(() => {
    const id = setInterval(() => {
      setStep((s) => (s + 1) % STEPS.length);
    }, STEP_DURATION_MS);
    return () => clearInterval(id);
  }, []);

  const status = phase === 'slow' || phase === 'reconnecting' || phase === 'retrying' ? STATUS[phase] : null;
  const { icon: Icon, text } = status ?? STEPS[step];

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
        <span key={status ? phase : step} className="inline-flex items-center gap-1.5">
          <Icon className="h-3.5 w-3.5 shrink-0 text-muted-foreground animate-in fade-in zoom-in duration-300" />
          <span className="animate-in fade-in slide-in-from-bottom-1 duration-300 inline-block bg-clip-text text-sm text-transparent [background-size:200%_100%] animate-shimmer bg-gradient-to-r from-muted-foreground via-foreground to-muted-foreground">
            {text}
          </span>
        </span>
      </div>
    </div>
  );
}
