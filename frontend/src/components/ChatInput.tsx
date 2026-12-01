import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Send } from "lucide-react";
import { cn } from "@/lib/utils";

interface ChatInputProps {
  onSendMessage: (message: string) => void;
  isLoading?: boolean;
}

export function ChatInput({ onSendMessage, isLoading }: ChatInputProps) {
  const [message, setMessage] = useState("");

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (message.trim() && !isLoading) {
      onSendMessage(message.trim());
      setMessage("");
    }
  };

  const handleKeyPress = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSubmit(e);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="flex gap-3 p-3.5 panel-wood rounded-full">
      <div className="flex-1 relative">
        <Input
          value={message}
          onChange={(e) => setMessage(e.target.value)}
          onKeyPress={handleKeyPress}
          placeholder="Pergunte sobre Stardew Valley..."
          disabled={isLoading}
          className={cn(
            "h-12 px-5 text-base rounded-full border-[3px] border-wood-dark/40 bg-card focus:border-primary/50 focus:ring-primary/20",
            "transition-smooth placeholder:text-muted-foreground/70"
          )}
        />
      </div>

      <Button
        type="submit"
        disabled={!message.trim() || isLoading}
        size="lg"
        className={cn(
          "rounded-full px-6 bg-gradient-farm hover:shadow-glow",
          "transition-smooth disabled:opacity-50"
        )}
      >
        <Send className="h-5 w-5" />
        <span className="sr-only">Enviar mensagem</span>
      </Button>
    </form>
  );
}