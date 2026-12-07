import { useRef, useEffect } from "react";
import { ScrollArea } from "@/components/ui/scroll-area";
import { ChatMessage } from "@/components/ChatMessage";
import { ChatInput } from "@/components/ChatInput";
import { ChatEmptyState } from "@/components/ChatEmptyState";
import { ThinkingIndicator } from "@/components/ThinkingIndicator";
import { ModSelector, ModSuggestionBanner } from "@/components/ModSelector";
import { useChat } from "@/contexts/ChatContext";
import { canEditMessage } from "@/lib/canEditMessage";
import { useAuthDialog } from "@/contexts/AuthDialogContext";
import { Loader2 } from "lucide-react";
import farmBackground from "@/assets/farm-background.jpg";
import junimoDefault from "@/assets/junimo.png";
import { junimoForChat } from "@/lib/junimoVariants";

export function StardewChat() {
  const {
    messages,
    isLoadingChat,
    isSending,
    sendPhase,
    sendMessage,
    retryMessage,
    discardMessage,
    cancelSending,
    resendCancelled,
    editMessage,
    editNotice,
    dismissEditNotice,
    isGuest,
    activeChatId,
  } = useChat();
  const { openAuth } = useAuthDialog();
  const scrollAreaRef = useRef<HTMLDivElement>(null);
  const assistantAvatar = activeChatId ? junimoForChat(activeChatId) : junimoDefault;

  const scrollToBottom = () => {
    const el = scrollAreaRef.current?.querySelector(
      "[data-radix-scroll-area-viewport]",
    );
    if (el) el.scrollTop = el.scrollHeight;
  };

  useEffect(() => {
    // tela inicial (sem mensagens) fica no topo — no celular ela é mais alta
    // que a tela e rolar pro fim cortava o título
    if (messages.length > 0) scrollToBottom();
  }, [messages, isSending]);

  const handleSendMessage = async (message: string) => {
    if (message.trim() === "") return;
    await sendMessage(message);
  };

  return (
    <div className="flex flex-col h-full bg-gradient-sky relative overflow-hidden">
      {/* h-full (não mais um calc(100vh-3rem) fixo): o header some quando
          não há conversa ativa, então a altura do header passou a ser
          variável — o <main> flex-1 em App.tsx já entrega a altura certa
          independente disso. */}
      {/* Background Image */}
      <div
        className="absolute inset-0 opacity-10 bg-cover bg-center bg-no-repeat"
        style={{ backgroundImage: `url(${farmBackground})` }}
      />
      <div className="absolute inset-0 bg-paper-grain" />

      {isGuest && (
        <div className="relative z-10 bg-accent/20 border-b border-accent/30 px-4 py-2 text-center text-xs text-muted-foreground">
          <span className="hidden sm:inline">Você está como visitante — </span>
          <span className="sm:hidden">Visitante — </span>
          <button
            className="text-primary hover:underline"
            onClick={() => openAuth({ tab: "register" })}
          >
            crie uma conta
          </button>{" "}
          pra salvar<span className="hidden sm:inline"> esta conversa no seu histórico</span>.
        </div>
      )}

      {/* Chat Area */}
      <div className="flex-1 relative z-10 flex flex-col min-h-0">
        <ScrollArea className="h-full" ref={scrollAreaRef}>
          <div className="container mx-auto flex min-h-full w-full max-w-4xl flex-1 flex-col px-4 py-6">
            {isLoadingChat ? (
              <div className="flex flex-1 items-center justify-center">
                <Loader2 className="h-6 w-6 animate-spin text-primary" />
              </div>
            ) : messages.length === 0 ? (
              <ChatEmptyState onPick={handleSendMessage}>
                <div className="space-y-2 text-left">
                  <ModSelector />
                  <ChatInput onSendMessage={handleSendMessage} isLoading={isSending} onStop={cancelSending} />
                </div>
              </ChatEmptyState>
            ) : (
              <>
                {messages.map((message, i) => (
                  <ChatMessage
                    key={message.id}
                    message={message.content}
                    isUser={message.role === "user"}
                    timestamp={new Date(message.timestamp)}
                    assistantAvatar={assistantAvatar}
                    sending={message.status === "sending"}
                    failed={
                      message.status === "failed"
                        ? {
                            error: message.error ?? "",
                            retryable: !!message.retryable,
                            nextRetryAt: message.nextRetryAt,
                          }
                        : undefined
                    }
                    onRetry={
                      message.client_id ? () => retryMessage(message.client_id!) : undefined
                    }
                    onDiscard={
                      message.client_id ? () => discardMessage(message.client_id!) : undefined
                    }
                    retryDisabled={isSending}
                    cancelled={message.status === "cancelled"}
                    onResend={
                      message.client_id
                        ? (text?: string) => resendCancelled(message.client_id!, text)
                        : undefined
                    }
                    onEdit={
                      canEditMessage(message, isGuest)
                        ? (text: string) => editMessage(message.id, text)
                        : undefined
                    }
                    editRemoves={messages.length - i - 1}
                    editDisabled={isSending}
                    editNotice={editNotice?.messageId === message.id ? editNotice.reason : undefined}
                    onDismissEditNotice={dismissEditNotice}
                  />
                ))}

                {isSending && <ThinkingIndicator avatarSrc={assistantAvatar} phase={sendPhase} />}
              </>
            )}
          </div>
        </ScrollArea>
      </div>

      {/* Input ancorado embaixo só depois que a conversa já começou — numa
          conversa nova ele mora dentro do ChatEmptyState, centralizado junto
          com a saudação (como a landing de novo chat do Claude), em vez de
          grudado no rodapé desde o início. */}
      {(isLoadingChat || messages.length > 0) && (
        <div className="relative z-10 px-4 pb-4 pt-2">
          <div className="container mx-auto max-w-4xl space-y-2">
            <ModSuggestionBanner />
            <ModSelector />
            <ChatInput onSendMessage={handleSendMessage} isLoading={isSending} onStop={cancelSending} />
          </div>
        </div>
      )}
    </div>
  );
}
