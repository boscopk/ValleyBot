import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { cn } from "@/lib/utils";
import { User } from "lucide-react";
import junimoStar from "@/assets/junimo-star.png";

interface ChatMessageProps {
  message: string;
  isUser: boolean;
  timestamp?: Date;
  /** Junimo desta conversa (mesma cor do item no sidebar). */
  assistantAvatar: string;
  /** Resposta acabou de chegar nesta sessão: "ta-da" com o Junimo da estrela. */
  celebrate?: boolean;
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

export function ChatMessage({
  message,
  isUser,
  timestamp,
  assistantAvatar,
  celebrate,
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
          <img
            src={celebrate ? junimoStar : assistantAvatar}
            alt=""
            className={cn(
              "h-6 w-6 object-contain",
              celebrate && "animate-in zoom-in-50 duration-500",
            )}
          />
        )}
      </div>

      <div className={cn("flex flex-col max-w-[80%]", isUser ? "items-end" : "items-start")}>
        <div
          className={cn(
            "rounded-2xl px-4 py-3 shadow-soft transition-smooth",
            isUser
              ? "bg-chat-user text-chat-user-foreground rounded-br-md"
              : "bg-chat-bot text-chat-bot-foreground rounded-bl-md",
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

        {timestamp && (
          <span className="text-xs text-muted-foreground mt-1 px-1">
            {timestamp.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
          </span>
        )}
      </div>
    </div>
  );
}
