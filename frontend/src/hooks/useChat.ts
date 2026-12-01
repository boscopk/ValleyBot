import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';

import { apiService, ApiError, ChatHistory, Message } from '@/services/api';
import { useAuth } from '@/contexts/AuthContext';
import { qk } from '@/lib/queryKeys';

let localSeq = 0;
const makeLocalMessage = (
  role: 'user' | 'assistant',
  content: string,
  chatId?: string | null,
): Message => {
  localSeq += 1;
  return {
    id: `local-${Date.now()}-${localSeq}`,
    chat_id: chatId ?? '',
    user_id: role === 'user' ? 'me' : 'bot',
    role,
    content,
    timestamp: new Date().toISOString(),
  };
};

/**
 * Conversa ativa.
 * - Logado: carrega o chat da URL (`/chat/:chatId`) e o back persiste tudo.
 * - Visitante: conversa só em memória; manda `history` a cada envio e trata o
 *   rate limit (`429` + `Retry-After`).
 * O estado é lido da URL, então o sidebar só navega — nada de estado duplicado.
 */
export function useChatController() {
  const { isAuthenticated, isLoading: authLoading } = useAuth();
  const { chatId } = useParams<{ chatId: string }>();
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const [messages, setMessages] = useState<Message[]>([]);
  const [isLoadingChat, setIsLoadingChat] = useState(false);
  const [isSending, setIsSending] = useState(false);
  // quando acabamos de criar o chat, evita um reload que sobrescreveria o
  // estado local que já tem a conversa.
  const skipNextLoad = useRef<string | null>(null);

  useEffect(() => {
    if (authLoading) return;

    if (!isAuthenticated || !chatId) {
      setMessages([]);
      return;
    }

    if (skipNextLoad.current === chatId) {
      skipNextLoad.current = null;
      return;
    }

    let cancelled = false;
    setIsLoadingChat(true);
    apiService
      .getChatMessages(chatId)
      .then((msgs) => {
        if (!cancelled) setMessages(msgs);
      })
      .catch(() => {
        if (!cancelled) toast.error('Erro ao carregar a conversa.');
      })
      .finally(() => {
        if (!cancelled) setIsLoadingChat(false);
      });

    return () => {
      cancelled = true;
    };
  }, [authLoading, isAuthenticated, chatId]);

  const sendMessage = useCallback(
    async (text: string) => {
      const trimmed = text.trim();
      if (!trimmed || isSending) return;

      const userMsg = makeLocalMessage('user', trimmed, chatId);
      const historyBefore = messages;
      setMessages((prev) => [...prev, userMsg]);
      setIsSending(true);

      try {
        const guestHistory = !isAuthenticated
          ? historyBefore.map((m) => ({
              role: m.role === 'user' ? ('user' as const) : ('assistant' as const),
              content: m.content,
            }))
          : undefined;

        const res = await apiService.sendMessage(
          trimmed,
          isAuthenticated ? chatId ?? null : null,
          guestHistory,
        );

        setMessages((prev) => [
          ...prev,
          makeLocalMessage('assistant', res.response, res.chat_id ?? chatId),
        ]);

        if (isAuthenticated) {
          queryClient.invalidateQueries({ queryKey: qk.chatHistory });
          if (res.chat_id && res.chat_id !== chatId) {
            skipNextLoad.current = res.chat_id;
            navigate(`/chat/${res.chat_id}`, { replace: true });
          }
        }
      } catch (err) {
        setMessages((prev) => prev.filter((m) => m.id !== userMsg.id));
        if (err instanceof ApiError && err.status === 429) {
          toast.error(
            `Limite de mensagens de visitante atingido. Tente de novo em ${
              err.retryAfter ?? 60
            }s.`,
          );
        } else {
          toast.error('Erro ao enviar mensagem.');
        }
      } finally {
        setIsSending(false);
      }
    },
    [isAuthenticated, chatId, isSending, messages, navigate, queryClient],
  );

  const startNewChat = useCallback(() => {
    setMessages([]);
    navigate('/');
  }, [navigate]);

  return {
    messages,
    isLoadingChat,
    isSending,
    sendMessage,
    startNewChat,
    activeChatId: chatId ?? null,
    isGuest: !isAuthenticated,
  };
}

/** Lista de conversas do usuário (sidebar). Só busca quando logado. */
export function useChatHistory() {
  const { isAuthenticated } = useAuth();
  return useQuery({
    queryKey: qk.chatHistory,
    queryFn: () => apiService.getChatHistory(),
    enabled: isAuthenticated,
  });
}

export function useDeleteChat() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => apiService.deleteChat(id),
    onSuccess: (_data, id) => {
      queryClient.setQueryData<ChatHistory[]>(qk.chatHistory, (prev) =>
        (prev ?? []).filter((c) => c.id !== id),
      );
      toast.success('Conversa excluída.');
    },
    onError: () => toast.error('Erro ao excluir a conversa.'),
  });
}
