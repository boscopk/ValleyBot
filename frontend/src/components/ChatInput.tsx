import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Send, Square } from "lucide-react";
import { cn } from "@/lib/utils";

interface ChatInputProps {
  onSendMessage: (message: string) => void;
  /** Esperando a resposta: o botão vira "Parar" (se `onStop` vier). */
  isLoading?: boolean;
  onStop?: () => void;
}

/**
 * A caixa nunca fica desabilitada: dá pra ir escrevendo a próxima pergunta
 * enquanto a IA responde. Só o envio espera — Enter não faz nada até a
 * resposta chegar (ou a pessoa clicar em Parar), e o texto continua ali.
 */
export function ChatInput({ onSendMessage, isLoading, onStop }: ChatInputProps) {
  const [message, setMessage] = useState("");

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (message.trim() && !isLoading) {
      onSendMessage(message.trim());
      setMessage("");
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSubmit(e);
    }
  };

  const showStop = isLoading && !!onStop;

  return (
    <form onSubmit={handleSubmit} className="flex gap-2 sm:gap-3 p-2.5 sm:p-3.5 panel-wood rounded-full">
      <div className="flex-1 relative min-w-0">
        <Input
          value={message}
          onChange={(e) => setMessage(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder={isLoading ? "Escreva a próxima..." : "Pergunte sobre o vale..."}
          enterKeyHint="send"
          aria-label="Sua pergunta"
          className={cn(
            // text-base (16px) no celular: abaixo disso o iPhone dá zoom ao focar
            "h-11 sm:h-12 px-4 sm:px-5 text-base rounded-full border-[3px] border-wood-dark/40 bg-card focus:border-primary/50 focus:ring-primary/20",
            "transition-smooth placeholder:text-muted-foreground/70"
          )}
        />
      </div>

      {showStop ? (
        <Button
          type="button"
          onClick={onStop}
          size="lg"
          title="Parar resposta"
          className="h-11 sm:h-12 shrink-0 rounded-full px-5 sm:px-6 bg-wood-dark text-primary-foreground hover:brightness-110 transition-smooth"
        >
          <Square className="h-4 w-4 fill-current" />
          <span className="sr-only">Parar resposta</span>
        </Button>
      ) : (
        <Button
          type="submit"
          disabled={!message.trim() || isLoading}
          size="lg"
          className={cn(
            "h-11 sm:h-12 shrink-0 rounded-full px-5 sm:px-6 bg-gradient-farm hover:shadow-glow",
            "transition-smooth disabled:opacity-50"
          )}
        >
          <Send className="h-5 w-5" />
          <span className="sr-only">Enviar mensagem</span>
        </Button>
      )}
    </form>
  );
}
