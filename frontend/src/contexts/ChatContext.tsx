import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from 'react';
import type { ReactNode } from 'react';
import { useNavigate, useMatch } from 'react-router-dom';
import { useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';

import { apiService, ApiError, Message } from '@/services/api';
import { useAuth } from '@/contexts/AuthContext';
import { qk } from '@/lib/queryKeys';
import {
  clearGuestChat,
  isImportable,
  loadGuestChat,
  saveGuestChat,
} from '@/lib/guestChat';

// Mesmo limite do back (ChatSendRequest.history). Sem cortar, a 11ª pergunta
// de um visitante voltava 422.
const GUEST_HISTORY_MAX = 20;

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

interface ChatContextValue {
  messages: Message[];
  isLoadingChat: boolean;
  isSending: boolean;
  sendMessage: (text: string) => Promise<void>;
  startNewChat: () => void;
  activeChatId: string | null;
  isGuest: boolean;
}

const toTurns = (msgs: Message[]) =>
  msgs.map((m) => ({
    role: m.role === 'user' ? ('user' as const) : ('assistant' as const),
    content: m.content,
  }));

const ChatContext = createContext<ChatContextValue | undefined>(undefined);

/**
 * Dona da conversa ativa. Mora acima do `<Outlet>` (em `AppLayout`), não
 * dentro da página de chat — a página troca de instância ao navegar de "/"
 * para "/chat/:chatId" (são `<Route>`s diferentes), então qualquer estado
 * guardado nela mesma (ou numa ref dela) morre nesse instante. Esse era o bug:
 * a conversa sumia da tela e só sobrava no histórico do sidebar, porque o
 * sidebar lê de uma `useQuery` (que vive fora da árvore de componentes) e a
 * área de chat lia de `useState` local (que não sobrevive ao remount).
 *
 * - Logado: carrega o chat da URL e o back persiste tudo.
 * - Visitante: o back não salva nada; manda `history` a cada envio e trata
 *   o rate limit (`429` + `Retry-After`). A conversa fica no navegador
 *   (`lib/guestChat`) e, quando a pessoa entra/cria conta, é importada pra
 *   conta (`POST /chat/import`) e vira o primeiro chat do histórico.
 */
export function ChatProvider({ children }: { children: ReactNode }) {
  const { isAuthenticated, isLoading: authLoading } = useAuth();
  const match = useMatch('/chat/:chatId');
  const chatId = match?.params.chatId ?? null;
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const [messages, setMessages] = useState<Message[]>([]);
  const [isLoadingChat, setIsLoadingChat] = useState(false);
  const [isSending, setIsSending] = useState(false);
  // quando acabamos de criar o chat, evita um reload que sobrescreveria o
  // estado que já tem a conversa.
  const skipNextLoad = useRef<string | null>(null);
  // importação da conversa de visitante em andamento (não limpar a tela)
  const importing = useRef(false);

  // Atualizar/fechar a aba enquanto uma mensagem está em trânsito cancela a
  // requisição no navegador — o cliente nunca fica sabendo da resposta (nem
  // do chat_id, se for uma conversa nova). Avisa antes de deixar isso acontecer.
  useEffect(() => {
    if (!isSending) return;
    const handler = (e: BeforeUnloadEvent) => {
      e.preventDefault();
      e.returnValue = '';
    };
    window.addEventListener('beforeunload', handler);
    return () => window.removeEventListener('beforeunload', handler);
  }, [isSending]);

  // Acabou de entrar com uma conversa de visitante guardada → salva na conta.
  // Declarado ANTES do efeito de carregar o chat: os dois rodam no mesmo
  // commit e aquele precisa ver `importing` já ligado pra não limpar a tela.
  //
  // Robustez: a conversa só sai do navegador DEPOIS que o back confirma. Se a
  // página recarregar no meio, a rede cair ou o back reiniciar, ela continua
  // guardada e a próxima carga tenta de novo com o MESMO importId — o back
  // devolve o chat já criado em vez de duplicar (índice único no banco).
  useEffect(() => {
    if (authLoading || !isAuthenticated || importing.current) return;
    const guest = loadGuestChat();
    if (!guest) return;
    if (!isImportable(guest.turns)) {
      clearGuestChat();
      return;
    }

    importing.current = true;
    setMessages(guest.turns.map((t) => makeLocalMessage(t.role, t.content)));
    apiService
      .importGuestChat(guest.importId, guest.turns)
      .then((res) => {
        clearGuestChat();
        queryClient.invalidateQueries({ queryKey: qk.chatHistory });
        setMessages((prev) => prev.map((m) => ({ ...m, chat_id: res.chat_id })));
        skipNextLoad.current = res.chat_id;
        navigate(`/chat/${res.chat_id}`, { replace: true });
        toast.success('Sua conversa foi salva no histórico.');
      })
      .catch((err) => {
        // 400/422: a conversa é inválida pro back, tentar de novo não adianta.
        // Rede, 5xx, 429: mantém guardada e tenta na próxima carga da página.
        const permanent =
          err instanceof ApiError && err.status >= 400 && err.status < 500 && err.status !== 429;
        if (permanent) clearGuestChat();
        toast.error(
          permanent
            ? 'Não foi possível salvar a conversa de visitante na sua conta.'
            : 'Não deu pra salvar a conversa agora — vamos tentar de novo quando você voltar.',
        );
      })
      .finally(() => {
        importing.current = false;
      });
  }, [authLoading, isAuthenticated, navigate, queryClient]);

  useEffect(() => {
    if (authLoading) return;

    if (!isAuthenticated) {
      // Visitante: recupera a conversa guardada (recarregou a página, voltou
      // do Google sem concluir o login, etc).
      setMessages(
        (loadGuestChat()?.turns ?? []).map((t) => makeLocalMessage(t.role, t.content)),
      );
      return;
    }

    if (!chatId) {
      if (!importing.current) setMessages([]);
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
          ? toTurns(historyBefore).slice(-GUEST_HISTORY_MAX)
          : undefined;

        const res = await apiService.sendMessage(
          trimmed,
          isAuthenticated ? chatId ?? null : null,
          guestHistory,
        );

        const assistantMsg = makeLocalMessage(
          'assistant',
          res.response,
          res.chat_id ?? chatId,
        );
        setMessages((prev) => [...prev, assistantMsg]);
        if (!isAuthenticated) {
          saveGuestChat(toTurns([...historyBefore, userMsg, assistantMsg]));
        }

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
    if (!isAuthenticated) clearGuestChat();
    navigate('/');
  }, [navigate, isAuthenticated]);

  const value = useMemo<ChatContextValue>(
    () => ({
      messages,
      isLoadingChat,
      isSending,
      sendMessage,
      startNewChat,
      activeChatId: chatId,
      isGuest: !isAuthenticated,
    }),
    [
      messages,
      isLoadingChat,
      isSending,
      sendMessage,
      startNewChat,
      chatId,
      isAuthenticated,
    ],
  );

  return <ChatContext.Provider value={value}>{children}</ChatContext.Provider>;
}

export function useChat() {
  const ctx = useContext(ChatContext);
  if (!ctx) {
    throw new Error('useChat deve ser usado dentro de ChatProvider');
  }
  return ctx;
}
