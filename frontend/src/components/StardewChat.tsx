import { useRef, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { ScrollArea } from "@/components/ui/scroll-area";
import { ChatMessage } from "@/components/ChatMessage";
import { ChatInput } from "@/components/ChatInput";
import { useChatController } from "@/hooks/useChat";
import { Sparkles, Loader2 } from "lucide-react";
import farmBackground from "@/assets/farm-background.jpg";

export function StardewChat() {
  const { messages, isLoadingChat, isSending, sendMessage, isGuest } =
    useChatController();
  const navigate = useNavigate();
  const scrollAreaRef = useRef<HTMLDivElement>(null);

  const scrollToBottom = () => {
    const el = scrollAreaRef.current?.querySelector(
      "[data-radix-scroll-area-viewport]",
    );
    if (el) el.scrollTop = el.scrollHeight;
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, isSending]);

  const handleSendMessage = async (message: string) => {
    if (message.trim() === "") return;
    await sendMessage(message);
  };

  return (
    <div className="flex flex-col h-[calc(100vh-3rem)] bg-gradient-sky relative overflow-hidden">
      {/* Background Image */}
      <div
        className="absolute inset-0 opacity-10 bg-cover bg-center bg-no-repeat"
        style={{ backgroundImage: `url(${farmBackground})` }}
      />

      {isGuest && (
        <div className="relative z-10 bg-accent/20 border-b border-accent/30 px-4 py-2 text-center text-xs text-muted-foreground">
          Você está como visitante — as conversas não são salvas.{" "}
          <button
            className="text-primary hover:underline"
            onClick={() => navigate("/auth")}
          >
            Entrar
          </button>
        </div>
      )}

      {/* Chat Area */}
      <div className="flex-1 relative z-10 flex flex-col min-h-0">
        <ScrollArea className="h-full" ref={scrollAreaRef}>
          <div className="container mx-auto px-4 py-6 max-w-4xl">
            {isLoadingChat ? (
              <div className="flex justify-center py-12">
                <Loader2 className="h-6 w-6 animate-spin text-primary" />
              </div>
            ) : (
              <>
                {messages.length === 0 && (
                  <div className="flex gap-3 mb-6">
                    <div className="flex-shrink-0 w-8 h-8 rounded-full bg-chat-bot text-chat-bot-foreground flex items-center justify-center shadow-soft">
                      <Sparkles className="h-4 w-4" />
                    </div>
                    <div className="bg-chat-bot text-chat-bot-foreground rounded-lg rounded-bl-sm px-4 py-3 shadow-soft max-w-md">
                      <p>
                        Olá, fazendeiro! 🌾 Sou seu assistente especializado em
                        Stardew Valley. Posso te ajudar com dicas sobre cultivo,
                        relacionamentos, mineração, pesca e muito mais! O que você
                        gostaria de saber sobre o vale?
                      </p>
                    </div>
                  </div>
                )}

                {messages.map((message) => (
                  <ChatMessage
                    key={message.id}
                    message={message.content}
                    isUser={message.role === "user"}
                    timestamp={new Date(message.timestamp)}
                  />
                ))}

                {isSending && (
                  <div className="flex gap-3 mb-6">
                    <div className="flex-shrink-0 w-8 h-8 rounded-full bg-chat-bot text-chat-bot-foreground flex items-center justify-center shadow-soft">
                      <Sparkles className="h-4 w-4 animate-pulse" />
                    </div>
                    <div className="bg-chat-bot text-chat-bot-foreground rounded-lg rounded-bl-sm px-4 py-3 shadow-soft">
                      <div className="flex gap-1">
                        <div className="w-2 h-2 bg-current rounded-full animate-pulse"></div>
                        <div
                          className="w-2 h-2 bg-current rounded-full animate-pulse"
                          style={{ animationDelay: "0.2s" }}
                        ></div>
                        <div
                          className="w-2 h-2 bg-current rounded-full animate-pulse"
                          style={{ animationDelay: "0.4s" }}
                        ></div>
                      </div>
                    </div>
                  </div>
                )}
              </>
            )}
          </div>
        </ScrollArea>
      </div>

      {/* Input Area */}
      <div className="relative z-10 bg-card/90 backdrop-blur-sm border-t border-border/50">
        <div className="container mx-auto max-w-4xl">
          <ChatInput onSendMessage={handleSendMessage} isLoading={isSending} />
        </div>
      </div>
    </div>
  );
}
