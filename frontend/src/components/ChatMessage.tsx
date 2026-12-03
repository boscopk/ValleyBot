import { useEffect, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { cn } from "@/lib/utils";
import { AlertCircle, RotateCw, User, X } from "lucide-react";

interface ChatMessageProps {
  message: string;
  isUser: boolean;
  timestamp?: Date;
  /** Junimo desta conversa (mesma cor do item no sidebar). */
  assistantAvatar: string;
  /** Mensagem do usuário que não foi entregue: mostra o motivo e as ações. */
  /** `nextRetryAt`: está na fila, o app tenta de novo sozinho nesse horário. */
  failed?: { error: string; retryable: boolean; nextRetryAt?: number };
  /** Aguardando resposta (fica levemente apagada). */
  sending?: boolean;
  onRetry?: () => void;
  onDiscard?: () => void;
  /** Bloqueia "Tentar de novo" enquanto outra mensagem está sendo enviada. */
  retryDisabled?: boolean;
}

// Classes do @tailwindcss/typography ajustadas pro tamanho de uma bolha de
// chat: espaçamento mais compacto e cor sempre herdada da bolha (light/dark),
// em vez da paleta cinza padrão do plugin.
const markdownClasses = cn(
  "prose prose-sm max-w-none [&_*]:text-inherit",
  "prose-p:my-2 prose-headings:my-2 prose-headings:font-semibold",
  "prose-ul:my-2 prose-ol:my-2 prose-li:my-0.5",
  "prose-strong:font-semibold prose-a:text-primary prose-a:underline",
  "prose-blockquote:border-l-2 prose-blockquote:border-current/30 prose-blockquote:pl-3 prose-blockquote:italic",
  "prose-code:rounded prose-code:bg-foreground/10 prose-code:px-1 prose-code:py-0.5 prose-code:before:content-none prose-code:after:content-none",
  "prose-pre:my-2 prose-pre:rounded-md prose-pre:bg-black/80 prose-pre:text-white",
  "first:[&>*]:mt-0 last:[&>*]:mb-0",
);

/** " Tentando de novo sozinho em 18s." — atualiza a cada segundo. */
function RetryCountdown({ at }: { at: number }) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(id);
  }, []);
  const s = Math.max(0, Math.ceil((at - now) / 1000));
  const when = s >= 60 ? `${Math.floor(s / 60)}min${s % 60 ? ` ${s % 60}s` : ""}` : `${s}s`;
  return <> Tentando de novo sozinho em {when}.</>;
}

export function ChatMessage({
  message,
  isUser,
  timestamp,
  assistantAvatar,
  failed,
  sending,
  onRetry,
  onDiscard,
  retryDisabled,
}: ChatMessageProps) {
  return (
    <div
      className={cn(
        "flex gap-3 mb-6 animate-in fade-in slide-in-from-bottom-2 duration-300",
        isUser ? "flex-row-reverse" : "flex-row",
      )}
    >
      <div
        className={cn(
          "flex-shrink-0 w-8 h-8 rounded-full flex items-center justify-center shadow-soft",
          isUser ? "bg-chat-user text-chat-user-foreground" : "bg-card",
        )}
      >
        {isUser ? (
          <User className="h-4 w-4" />
        ) : (
          <img src={assistantAvatar} alt="" className="h-6 w-6 object-contain" />
        )}
      </div>

      <div className={cn("flex flex-col max-w-[80%]", isUser ? "items-end" : "items-start")}>
        <div
          className={cn(
            "rounded-2xl px-4 py-3 shadow-soft transition-smooth",
            isUser
              ? "bg-chat-user text-chat-user-foreground rounded-br-md"
              : "bg-chat-bot text-chat-bot-foreground rounded-bl-md border-wood-bevel",
            sending && "opacity-70",
            failed && "opacity-60 ring-2 ring-destructive/50",
          )}
        >
          {isUser ? (
            <p className="text-sm leading-relaxed whitespace-pre-wrap">{message}</p>
          ) : (
            <div className={markdownClasses}>
              <ReactMarkdown remarkPlugins={[remarkGfm]}>{message}</ReactMarkdown>
            </div>
          )}
        </div>

        {failed && (
          <div
            role="alert"
            className="mt-2 flex max-w-full flex-col items-end gap-2 rounded-xl border border-destructive/30 bg-destructive/5 px-3 py-2 text-right"
          >
            <p className="flex items-start gap-1.5 text-xs text-destructive">
              <AlertCircle className="mt-px h-3.5 w-3.5 shrink-0" />
              <span>
                Não enviada. {failed.error}
                {failed.nextRetryAt && <RetryCountdown at={failed.nextRetryAt} />}
              </span>
            </p>
            <div className="flex gap-2">
              {failed.retryable && onRetry && (
                <button
                  type="button"
                  onClick={onRetry}
                  disabled={retryDisabled}
                  className="inline-flex items-center gap-1 rounded-lg bg-primary px-2.5 py-1 text-xs font-medium text-primary-foreground transition-smooth hover:brightness-110 disabled:opacity-50"
                >
                  <RotateCw className="h-3 w-3" />
                  {failed.nextRetryAt ? "Tentar agora" : "Tentar de novo"}
                </button>
              )}
              {onDiscard && (
                <button
                  type="button"
                  onClick={onDiscard}
                  className="inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-xs text-muted-foreground transition-smooth hover:bg-muted hover:text-foreground"
                >
                  <X className="h-3 w-3" />
                  Descartar
                </button>
              )}
            </div>
          </div>
        )}

        {timestamp && !failed && (
          <span className="text-xs text-muted-foreground mt-1 px-1">
            {timestamp.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
          </span>
        )}
      </div>
    </div>
  );
}
