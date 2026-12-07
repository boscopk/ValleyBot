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

import { apiService, ApiError, ChatHistory, Message, SendMessageResponse } from '@/services/api';
import { useAuth } from '@/contexts/AuthContext';
import { qk } from '@/lib/queryKeys';
import {
  clearGuestChat,
  isImportable,
  loadGuestChat,
  saveGuestChat,
  clampTurn,
} from '@/lib/guestChat';
import { describeError, isAutoRetryable, isRetryable } from '@/lib/errors';
import { CancelledError, NetworkError } from '@/services/api';
import { clearPending, loadPending, newClientId, savePending } from '@/lib/pendingMessage';
import { canEditMessage } from '@/lib/canEditMessage';
import {
  loadDefaultMods,
  MOD_BY_KEY,
  normalizeMods,
  saveDefaultMods,
  type ModKey,
} from '@/lib/mods';

// Tentativas automáticas antes de a mensagem ficar com "Tentar de novo".
// - Sem conexão com o servidor (reiniciando, deploy, acordando no Render):
//   insiste por até ~2 min, espaçando — um restart leva de segundos a ~1 min.
// - O servidor respondeu com erro temporário (IA ou banco fora): 3 vezes. Se a
//   IA continua fora depois disso, insistir só prende a pessoa na espera.
const NETWORK_RETRY_DELAYS_MS = [2000, 3000, 5000, 8000, 10000, 15000];
const NETWORK_RETRY_BUDGET_MS = 120_000;
const SERVER_RETRY_DELAYS_MS = [3000, 8000, 15000];
// Se mesmo assim não deu, a mensagem NÃO fica esperando um clique: entra numa
// fila e o app tenta de novo sozinho, cada vez mais espaçado, por até 15 min
// (o mesmo prazo da mensagem pendente). A pessoa vê a contagem e pode tentar
// agora ou descartar; quando o serviço voltar, a resposta aparece sozinha.
const QUEUE_RETRY_DELAYS_MS = [20_000, 40_000, 60_000, 120_000];
const QUEUE_WINDOW_MS = 15 * 60 * 1000;
// A partir daqui o indicador avisa que o servidor pode estar acordando.
const SLOW_AFTER_MS = 8000;

/** O que mostrar enquanto espera a resposta. */
export type SendPhase = 'idle' | 'waiting' | 'slow' | 'reconnecting' | 'retrying';

/** Espera `ms`, ou até a internet voltar se o navegador está offline. Sai
 * na hora se a pessoa clicar em Parar. */
const waitBeforeRetry = (ms: number, offline: boolean, signal: AbortSignal) =>
  new Promise<void>((resolve) => {
    const done = () => {
      clearTimeout(t);
      window.removeEventListener('online', done);
      signal.removeEventListener('abort', done);
      resolve();
    };
    const t = setTimeout(done, offline ? Math.max(ms, 15000) : ms);
    if (offline) window.addEventListener('online', done);
    signal.addEventListener('abort', done);
  });

/** Parar (aborto local) ou o back confirmou que foi cancelada (409). */
const isCancelled = (err: unknown) =>
  err instanceof CancelledError || (err instanceof ApiError && err.code === 'cancelled');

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

/** Edição em andamento: o que restaurar se não der certo. */
interface EditJob {
  /** A conversa como estava antes da edição. */
  snapshot: Message[];
  /** Posição da pergunta editada em `snapshot`. */
  index: number;
  /** Como o back acha a pergunta: id do banco, ou o client_id (mensagem desta sessão). */
  target: { messageId?: string; clientId?: string };
}

/** "Edição não aplicada" mostrado embaixo da pergunta restaurada. */
export interface EditNotice {
  messageId: string;
  reason: string;
}

interface ChatContextValue {
  messages: Message[];
  isLoadingChat: boolean;
  isSending: boolean;
  sendPhase: SendPhase;
  sendMessage: (text: string) => Promise<void>;
  /** Reenvia uma mensagem que falhou (mesmo client_id: o back não duplica). */
  retryMessage: (clientId: string) => void;
  /** Tira da tela uma mensagem que falhou ou foi cancelada. */
  discardMessage: (clientId: string) => void;
  /** Botão Parar: interrompe a resposta que está sendo gerada. */
  cancelSending: () => void;
  /** Manda de novo uma pergunta cancelada (opcionalmente com texto editado). */
  resendCancelled: (clientId: string, text?: string) => void;
  /** Troca a pergunta `messageId` pelo texto novo e apaga tudo depois dela. */
  editMessage: (messageId: string, text: string) => void;
  editNotice: EditNotice | null;
  dismissEditNotice: () => void;
  startNewChat: () => void;
  activeChatId: string | null;
  isGuest: boolean;
  /** Mods do "Meu jogo" valendo nesta conversa. */
  mods: ModKey[];
  setMods: (mods: ModKey[]) => void;
  /** Mods que a última resposta sugeriu ligar (vazio = nenhuma sugestão). */
  modSuggestion: ModKey[];
  acceptModSuggestion: () => void;
  dismissModSuggestion: () => void;
}

// Só o que foi de fato respondido entra no histórico/contexto (nunca uma
// mensagem que falhou ou ainda está esperando resposta).
const delivered = (msgs: Message[]) => msgs.filter((m) => !m.status);

const toTurns = (msgs: Message[]) =>
  delivered(msgs).map((m) =>
    clampTurn({
      role: m.role === 'user' ? ('user' as const) : ('assistant' as const),
      content: m.content,
    }),
  );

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
 *
 * Robustez do envio (ninguém fica preso nem perde o que digitou):
 * - timeout em toda chamada; erro de rede/servidor fora/IA sobrecarregada é
 *   tentado de novo sozinho (com aviso "Reconectando..."); se ainda assim não
 *   der, a mensagem fica na tela com o motivo e "Tentar de novo";
 * - cada mensagem tem um `client_id`; reenviar nunca duplica (o back devolve
 *   a resposta já salva — migration 0009);
 * - a mensagem sem resposta fica guardada no navegador (`lib/pendingMessage`):
 *   recarregou, fechou a aba, o servidor caiu? Ao voltar, ela é reenviada
 *   sozinha — continua de onde parou.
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
  const [sendPhase, setSendPhase] = useState<SendPhase>('idle');
  const [editNotice, setEditNotice] = useState<EditNotice | null>(null);
  // fila de reenvio automático (por client_id)
  const queueTimers = useRef(new Map<string, ReturnType<typeof setTimeout>>());
  const queueTries = useRef(new Map<string, { n: number; since: number }>());
  // envio em andamento (pro botão Parar)
  const activeSend = useRef<{ clientId: string; controller: AbortController } | null>(null);
  const deliverRef = useRef<
    (text: string, clientId: string, retry: boolean, edit?: EditJob) => Promise<void>
  >();
  // Qual conversa já está carregada na tela ('guest', 'root' = conversa nova,
  // ou o chat_id). O "continuar de onde parou" espera isso pra não reenviar
  // antes do histórico aparecer.
  const [loadedKey, setLoadedKey] = useState<string | null>(null);
  const messagesRef = useRef<Message[]>([]);
  messagesRef.current = messages;
  const chatIdRef = useRef<string | null>(chatId);
  chatIdRef.current = chatId;
  const sendingRef = useRef(false);
  const resumed = useRef(false);
  // quando acabamos de criar o chat, evita um reload que sobrescreveria o
  // estado que já tem a conversa.
  const skipNextLoad = useRef<string | null>(null);
  // importação da conversa de visitante em andamento (não limpar a tela)
  const importing = useRef(false);
  // Mods "Meu jogo". Logado, numa conversa existente, só mandamos `mods` depois
  // de saber os salvos nela (modsKnown) — senão um envio rápido logo ao abrir
  // a conversa mandaria [] e apagaria a escolha salva. Sem saber, o campo vai
  // omitido e o back usa os da conversa.
  const [mods, setModsState] = useState<ModKey[]>(() => loadDefaultMods());
  const modsRef = useRef<ModKey[]>(mods);
  modsRef.current = mods;
  const modsKnown = useRef(true);
  const [modSuggestion, setModSuggestion] = useState<ModKey[]>([]);
  // "Agora não" vale pra conversa toda (não insiste a cada pergunta)
  const dismissedSuggestions = useRef(new Set<string>());

  // Acorda o back logo que o site abre (plano free do Render dorme).
  useEffect(() => {
    void apiService.ping();
  }, []);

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
            ? `Não foi possível salvar a conversa de visitante: ${describeError(err)}`
            : `Não deu pra salvar a conversa agora (${describeError(err)}) — vamos tentar de novo quando você voltar.`,
        );
      })
      .finally(() => {
        importing.current = false;
      });
  }, [authLoading, isAuthenticated, navigate, queryClient]);

  useEffect(() => {
    if (authLoading) return;
    setEditNotice(null);
    setModSuggestion([]);

    if (!isAuthenticated) {
      // Visitante: recupera a conversa guardada (recarregou a página, voltou
      // do Google sem concluir o login, etc).
      setMessages(
        (loadGuestChat()?.turns ?? []).map((t) => makeLocalMessage(t.role, t.content)),
      );
      setLoadedKey('guest');
      setModsState(loadDefaultMods());
      modsKnown.current = true;
      return;
    }

    if (!chatId) {
      if (!importing.current && !sendingRef.current) setMessages([]);
      setLoadedKey('root');
      if (!sendingRef.current) setModsState(loadDefaultMods());
      modsKnown.current = true;
      return;
    }

    if (skipNextLoad.current === chatId) {
      // conversa acabou de ser criada com os mods da tela: já são os dela
      skipNextLoad.current = null;
      setLoadedKey(chatId);
      modsKnown.current = true;
      return;
    }

    let cancelled = false;
    setLoadedKey(null);
    setIsLoadingChat(true);
    // Mods salvos na conversa (vêm na lista do histórico, que o sidebar já
    // costuma ter em cache).
    modsKnown.current = false;
    queryClient
      .fetchQuery({
        queryKey: qk.chatHistory,
        queryFn: () => apiService.getChatHistory(),
        staleTime: 30_000,
      })
      .then((chats: ChatHistory[]) => {
        if (cancelled) return;
        const chat = chats.find((c) => c.id === chatId);
        if (!chat) return; // continua "desconhecido": o back usa os salvos
        setModsState(normalizeMods(chat.mods));
        modsKnown.current = true;
      })
      .catch(() => {
        // sem a lista: os envios vão sem `mods` e o back usa os salvos
      });
    apiService
      .getChatMessages(chatId)
      .then((msgs) => {
        if (cancelled) return;
        setMessages(msgs);
        setLoadedKey(chatId);
      })
      .catch((err) => {
        if (!cancelled) toast.error(`Não foi possível abrir a conversa: ${describeError(err)}`);
      })
      .finally(() => {
        if (!cancelled) setIsLoadingChat(false);
      });

    return () => {
      cancelled = true;
    };
  }, [authLoading, isAuthenticated, chatId, queryClient]);

  const setMods = useCallback(
    (next: ModKey[]) => {
      const clean = normalizeMods(next);
      modsRef.current = clean;
      setModsState(clean);
      saveDefaultMods(clean);
      modsKnown.current = true;
      // ligou o que estava sendo sugerido: a sugestão some
      setModSuggestion((prev) => prev.filter((m) => !clean.includes(m)));

      // Logado numa conversa existente: grava na conversa já no clique (antes
      // só ia junto da próxima pergunta — saiu e voltou sem perguntar, voltava
      // pro jogo base). O cache do histórico é atualizado na hora, que é de
      // onde a conversa lê os mods ao ser reaberta.
      const id = chatIdRef.current;
      if (!isAuthenticated || !id) return;
      queryClient.setQueryData<ChatHistory[]>(qk.chatHistory, (prev) =>
        prev?.map((c) => (c.id === id ? { ...c, mods: clean } : c)),
      );
      apiService.updateChatMods(id, clean).catch((err) => {
        // a próxima pergunta manda os mods de novo e o back grava lá
        toast.error(`Não deu pra salvar o "Meu jogo" desta conversa: ${describeError(err)}`);
      });
    },
    [isAuthenticated, queryClient],
  );

  const modSuggestionRef = useRef<ModKey[]>([]);
  modSuggestionRef.current = modSuggestion;

  const acceptModSuggestion = useCallback(() => {
    const picked = modSuggestionRef.current;
    if (!picked.length) return;
    setMods([...modsRef.current, ...picked]);
    setModSuggestion([]);
    toast.success(`${picked.map((m) => MOD_BY_KEY[m].name).join(' e ')} ligado nesta conversa.`);
  }, [setMods]);

  const dismissModSuggestion = useCallback(() => {
    const where = chatIdRef.current ?? 'new';
    modSuggestionRef.current.forEach((m) => dismissedSuggestions.current.add(`${where}:${m}`));
    setModSuggestion([]);
  }, []);

  /** Tira a mensagem da fila (clicou, descartou, mandou outra...). */
  const dequeue = useCallback((clientId: string, forget = true) => {
    clearTimeout(queueTimers.current.get(clientId));
    queueTimers.current.delete(clientId);
    if (forget) queueTries.current.delete(clientId);
  }, []);

  /** Tenta agora uma mensagem da fila (se ainda estiver na tela, falhada). */
  const fireQueued = useCallback((clientId: string) => {
    queueTimers.current.delete(clientId);
    const msg = messagesRef.current.find((m) => m.client_id === clientId);
    if (!msg || msg.status !== 'failed') return;
    if (sendingRef.current) {
      // outra mensagem está indo agora: tenta logo depois
      queueTimers.current.set(clientId, setTimeout(() => fireQueued(clientId), 3000));
      return;
    }
    void deliverRef.current?.(msg.content, clientId, true);
  }, []);

  /** Agenda a próxima tentativa automática; devolve quando (ou undefined se o
   * prazo da fila acabou — aí só pelo botão). */
  const enqueueRetry = useCallback(
    (clientId: string): number | undefined => {
      const now = Date.now();
      const t = queueTries.current.get(clientId) ?? { n: 0, since: now };
      const delay = QUEUE_RETRY_DELAYS_MS[Math.min(t.n, QUEUE_RETRY_DELAYS_MS.length - 1)];
      if (now + delay - t.since > QUEUE_WINDOW_MS) {
        queueTries.current.delete(clientId);
        return undefined;
      }
      queueTries.current.set(clientId, { n: t.n + 1, since: t.since });
      dequeue(clientId, false);
      queueTimers.current.set(clientId, setTimeout(() => fireQueued(clientId), delay));
      return now + delay;
    },
    [dequeue, fireQueued],
  );

  // internet voltou → não espera a contagem
  useEffect(() => {
    const onOnline = () => [...queueTimers.current.keys()].forEach((id) => {
      dequeue(id, false);
      fireQueued(id);
    });
    window.addEventListener('online', onOnline);
    const timers = queueTimers.current;
    return () => {
      window.removeEventListener('online', onOnline);
      timers.forEach((t) => clearTimeout(t));
      timers.clear();
    };
  }, [dequeue, fireQueued]);

  /**
   * Volta a conversa ao que era antes de uma edição que falhou. Logado, confere
   * com o banco em seguida: num caso raro (o Parar chegou bem quando o back
   * gravava, ou a resposta se perdeu depois de salva) o banco pode já estar
   * diferente — aí a tela mostra o que está salvo de verdade.
   */
  const restoreEdit = useCallback(
    (edit: EditJob, clientId: string, reason: string, chatId: string | null) => {
      messagesRef.current = edit.snapshot;
      setMessages(edit.snapshot);
      const target = edit.snapshot[edit.index];
      setEditNotice(target ? { messageId: target.id, reason } : null);
      if (!chatId) return;
      apiService
        .getChatMessages(chatId)
        .then((saved) => {
          if (chatIdRef.current !== chatId || sendingRef.current) return;
          const applied = saved.some((m) => m.client_id === clientId);
          if (!applied && saved.length === delivered(edit.snapshot).length) return;
          messagesRef.current = saved;
          setMessages(saved);
          setEditNotice(null);
          if (applied) toast.success('A edição foi salva.');
          queryClient.invalidateQueries({ queryKey: qk.chatHistory });
        })
        .catch(() => {
          // só conferência; a tela já está no estado anterior
        });
    },
    [queryClient],
  );

  /**
   * Envia (ou reenvia) uma mensagem até ter resposta ou desistir.
   * `retry`: a mensagem já está na tela (falhou antes) — só muda o estado dela.
   */
  const deliver = useCallback(
    async (text: string, clientId: string, retry: boolean, edit?: EditJob) => {
      if (sendingRef.current) return;
      sendingRef.current = true;
      setIsSending(true);
      setSendPhase('waiting');

      const guest = !isAuthenticated;
      const sendChatId = guest ? null : chatIdRef.current;
      // contexto do visitante: só o que já foi respondido antes desta mensagem
      const history = guest
        ? toTurns(messagesRef.current.filter((m) => m.client_id !== clientId)).slice(
            -GUEST_HISTORY_MAX,
          )
        : undefined;

      const marked = retry
        ? messagesRef.current.map((m) =>
            m.client_id === clientId
              ? { ...m, status: 'sending' as const, error: undefined, nextRetryAt: undefined }
              : m,
          )
        : [
            ...messagesRef.current,
            { ...makeLocalMessage('user', text, sendChatId), client_id: clientId, status: 'sending' as const },
          ];
      messagesRef.current = marked;
      setMessages(marked);
      // edição não vai pro "continuar de onde parou": reenviar como pergunta
      // nova no fim da conversa seria outra coisa
      if (!edit) savePending({ clientId, text, chatId: sendChatId, guest });
      const controller = new AbortController();
      activeSend.current = { clientId, controller };
      // visitante e conversa nova sempre sabem; conversa existente só depois
      // de carregar os mods salvos (ver modsKnown)
      const sendMods = guest || !sendChatId || modsKnown.current ? modsRef.current : undefined;
      setModSuggestion([]);

      // "Tá demorando" só depois de SLOW_AFTER_MS *desta* tentativa.
      let slowTimer: ReturnType<typeof setTimeout> | undefined;
      const startAttempt = () => {
        clearTimeout(slowTimer);
        setSendPhase('waiting');
        slowTimer = setTimeout(
          () => setSendPhase((p) => (p === 'waiting' ? 'slow' : p)),
          SLOW_AFTER_MS,
        );
      };
      // A pessoa trocou de conversa enquanto esperava? Aí a resposta não é
      // pendurada na conversa errada (ela fica salva no back de qualquer jeito).
      const stillHere = () => guest || chatIdRef.current === sendChatId;

      try {
        let res: SendMessageResponse | undefined;
        const started = Date.now();
        let netTries = 0;
        let serverTries = 0;
        for (;;) {
          startAttempt();
          try {
            // mesmo clientId em toda tentativa: se uma anterior chegou a ser
            // salva, o back devolve ela em vez de responder de novo
            res =
              edit && !guest && sendChatId
                ? await apiService.editMessage(
                    sendChatId, edit.target, text, clientId, controller.signal, sendMods,
                  )
                : await apiService.sendMessage(
                    text, sendChatId, history, clientId, controller.signal, sendMods,
                  );
            break;
          } catch (err) {
            if (isCancelled(err) || !isAutoRetryable(err)) throw err;
            let delay: number;
            if (err instanceof NetworkError) {
              delay = NETWORK_RETRY_DELAYS_MS[Math.min(netTries++, NETWORK_RETRY_DELAYS_MS.length - 1)];
              if (Date.now() - started + delay > NETWORK_RETRY_BUDGET_MS) throw err;
              setSendPhase('reconnecting');
            } else {
              if (serverTries >= SERVER_RETRY_DELAYS_MS.length) throw err;
              delay = SERVER_RETRY_DELAYS_MS[serverTries++];
              setSendPhase('retrying');
            }
            clearTimeout(slowTimer);
            await waitBeforeRetry(
              delay, err instanceof NetworkError && err.kind === 'offline', controller.signal,
            );
            if (controller.signal.aborted) throw new CancelledError();
          }
        }
        if (!res) return;
        clearPending(clientId);
        queueTries.current.delete(clientId);

        if (stillHere()) {
          const next = [
            ...messagesRef.current.map((m) =>
              m.client_id === clientId
                ? { ...m, status: undefined, error: undefined, chat_id: res!.chat_id ?? m.chat_id }
                : m,
            ),
            makeLocalMessage('assistant', res.response, res.chat_id ?? sendChatId),
          ];
          messagesRef.current = next;
          setMessages(next);
          if (guest) saveGuestChat(toTurns(next));
          // Pergunta de mod desligado: oferece ligar (nunca liga sozinho).
          const key = res.chat_id ?? sendChatId ?? 'new';
          const suggest = normalizeMods(res.suggest_mods).filter(
            (m) =>
              !modsRef.current.includes(m) &&
              !dismissedSuggestions.current.has(`${key}:${m}`) &&
              !dismissedSuggestions.current.has(`new:${m}`),
          );
          setModSuggestion(suggest);
        }

        if (!guest) {
          queryClient.invalidateQueries({ queryKey: qk.chatHistory });
          if (res.chat_id && res.chat_id !== sendChatId && stillHere()) {
            skipNextLoad.current = res.chat_id;
            navigate(`/chat/${res.chat_id}`, { replace: true });
          }
        }
      } catch (err) {
        if (edit) {
          // Edição que não deu certo (IA fora, Parar, rede...): a conversa volta
          // a ser o que era — ninguém fica com ela cortada por causa de um erro.
          clearPending(clientId);
          if (stillHere()) {
            restoreEdit(
              edit,
              clientId,
              isCancelled(err) ? 'Você parou a resposta.' : describeError(err),
              guest ? null : sendChatId,
            );
          }
          return;
        }
        if (isCancelled(err)) {
          // Parar: não é erro. A pergunta fica marcada, com Reenviar/Editar/Descartar.
          clearPending(clientId);
          dequeue(clientId);
          const next = messagesRef.current.map((m) =>
            m.client_id === clientId
              ? { ...m, status: 'cancelled' as const, error: undefined, nextRetryAt: undefined }
              : m,
          );
          messagesRef.current = next;
          setMessages(next);
          return;
        }
        const canRetry = isRetryable(err);
        // erro definitivo (ex.: mensagem inválida): não adianta reenviar depois
        if (!canRetry) clearPending(clientId);
        const nextRetryAt = canRetry && stillHere() ? enqueueRetry(clientId) : undefined;
        const failed = messagesRef.current.map((m) =>
          m.client_id === clientId
            ? { ...m, status: 'failed' as const, error: describeError(err), retryable: canRetry, nextRetryAt }
            : m,
        );
        messagesRef.current = failed;
        setMessages(failed);
      } finally {
        clearTimeout(slowTimer);
        if (activeSend.current?.clientId === clientId) activeSend.current = null;
        sendingRef.current = false;
        setIsSending(false);
        setSendPhase('idle');
      }
    },
    [isAuthenticated, navigate, queryClient, enqueueRetry, dequeue, restoreEdit],
  );
  deliverRef.current = deliver;

  const cancelSending = useCallback(() => {
    const active = activeSend.current;
    if (!active) return;
    active.controller.abort();
    // Avisa o back (pra parar a IA e não salvar). Se falhar, tenta mais uma vez;
    // no pior caso a resposta fica salva no histórico — nada quebra.
    const tell = (attempt: number) =>
      apiService.cancelSend(active.clientId).catch(() => {
        if (attempt < 2) setTimeout(() => void tell(attempt + 1), 3000);
      });
    void tell(1);
  }, []);

  const resendCancelled = useCallback(
    (clientId: string, text?: string) => {
      if (sendingRef.current) return;
      const msg = messagesRef.current.find((m) => m.client_id === clientId);
      const content = (text ?? msg?.content ?? '').trim();
      if (!msg || !content) return;
      // client_id novo: o antigo ficou marcado como cancelado no back
      const fresh = newClientId();
      const next = messagesRef.current.map((m) =>
        m.client_id === clientId ? { ...m, client_id: fresh, content } : m,
      );
      messagesRef.current = next;
      setMessages(next);
      void deliver(content, fresh, true);
    },
    [deliver],
  );

  const editMessage = useCallback(
    (messageId: string, text: string) => {
      const content = text.trim();
      if (!content || sendingRef.current) return;
      const guest = !isAuthenticated;
      const snapshot = messagesRef.current;
      const index = snapshot.findIndex((m) => m.id === messageId);
      const target = snapshot[index];
      if (!target || !canEditMessage(target, guest)) return;

      // o que estava na fila de reenvio vai ser apagado (ou volta sem a contagem)
      [...queueTimers.current.keys()].forEach((id) => dequeue(id));
      const before = snapshot.map((m) => (m.nextRetryAt ? { ...m, nextRetryAt: undefined } : m));

      const fresh = newClientId();
      const truncated = [
        ...before.slice(0, index),
        { ...makeLocalMessage('user', content, target.chat_id), client_id: fresh },
      ];
      messagesRef.current = truncated;
      setMessages(truncated);
      setEditNotice(null);
      void deliver(content, fresh, true, {
        snapshot: before,
        index,
        target: target.id.startsWith('local-')
          ? { clientId: target.client_id ?? undefined }
          : { messageId: target.id },
      });
    },
    [deliver, dequeue, isAuthenticated],
  );

  const dismissEditNotice = useCallback(() => setEditNotice(null), []);

  const sendMessage = useCallback(
    async (text: string) => {
      const trimmed = text.trim();
      if (!trimmed || sendingRef.current) return;
      setEditNotice(null);
      // Mandou outra pergunta: a que estava na fila sai dela (senão a resposta
      // antiga chegaria depois da nova, fora de ordem). Continua com o botão.
      if (queueTimers.current.size) {
        [...queueTimers.current.keys()].forEach((id) => dequeue(id));
        const next = messagesRef.current.map((m) =>
          m.nextRetryAt ? { ...m, nextRetryAt: undefined } : m,
        );
        messagesRef.current = next;
        setMessages(next);
      }
      await deliver(trimmed, newClientId(), false);
    },
    [deliver, dequeue],
  );

  const retryMessage = useCallback(
    (clientId: string) => {
      dequeue(clientId, false);
      const msg = messagesRef.current.find((m) => m.client_id === clientId);
      if (msg) void deliver(msg.content, clientId, true);
    },
    [deliver, dequeue],
  );

  const discardMessage = useCallback((clientId: string) => {
    dequeue(clientId);
    clearPending(clientId);
    const next = messagesRef.current.filter((m) => m.client_id !== clientId);
    messagesRef.current = next;
    setMessages(next);
  }, [dequeue]);

  // Continua de onde parou: mensagem enviada que ficou sem resposta (página
  // recarregada, aba fechada, servidor caiu) é reenviada sozinha, no mesmo
  // lugar, com o mesmo client_id — se o back já tinha respondido, só devolve.
  useEffect(() => {
    if (authLoading || resumed.current || importing.current) return;
    const p = loadPending();
    if (!p) {
      resumed.current = true;
      return;
    }
    if (p.guest !== !isAuthenticated) {
      // era de visitante e agora está logado (a importação cuida da conversa)
      // ou o contrário: não reenvia.
      clearPending();
      resumed.current = true;
      return;
    }
    if (!p.guest && (p.chatId ?? null) !== chatId) {
      navigate(p.chatId ? `/chat/${p.chatId}` : '/', { replace: true });
      return;
    }
    const target = p.guest ? 'guest' : p.chatId ?? 'root';
    if (loadedKey !== target) return;

    resumed.current = true;
    if (messagesRef.current.some((m) => m.client_id === p.clientId)) {
      clearPending(); // já estava salva e carregou junto com a conversa
      return;
    }
    void deliver(p.text, p.clientId, false);
  }, [authLoading, isAuthenticated, chatId, loadedKey, navigate, deliver]);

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
      sendPhase,
      sendMessage,
      retryMessage,
      discardMessage,
      cancelSending,
      resendCancelled,
      editMessage,
      editNotice,
      dismissEditNotice,
      startNewChat,
      activeChatId: chatId,
      isGuest: !isAuthenticated,
      mods,
      setMods,
      modSuggestion,
      acceptModSuggestion,
      dismissModSuggestion,
    }),
    [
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
      startNewChat,
      chatId,
      isAuthenticated,
      mods,
      setMods,
      modSuggestion,
      acceptModSuggestion,
      dismissModSuggestion,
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
