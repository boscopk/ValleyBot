import { supabase } from '@/integrations/supabase/client';

// Base URL do back-end (FastAPI). Todos os endpoints de negócio ficam sob /api/v1.
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:5000';
const API_PREFIX = '/api/v1';

// ---------------------------------------------------------------------------
// Tipos — espelham components.schemas de ../ValleyBot/docs/openapi.json
// ---------------------------------------------------------------------------

/** Retorno de GET /api/v1/auth/me (claims do Supabase + perfil da app). */
export interface User {
  id: string;
  email: string | null;
  username: string | null;
  avatar_url: string | null;
  bio: string | null;
  is_admin: boolean;
  is_active: boolean;
  created_at: string | null;
}

export interface ChatHistory {
  id: string;
  user_id: string;
  title: string;
  season: string;
  day: number;
  last_message: string;
  created_at: string;
  updated_at: string;
  /** Mods marcados nesta conversa (`sve`, `rsv`). Vazio = jogo base. */
  mods?: string[];
}

export interface Message {
  id: string;
  chat_id: string;
  user_id: string;
  role: 'user' | 'assistant' | string;
  content: string;
  /** ISO date-time. Campo de data das mensagens é `timestamp` (não `created_at`). */
  timestamp: string;
  /** Id gerado pelo front no envio (idempotência do /chat/send). */
  client_id?: string | null;
  // ---- só no front (não vêm do back) ----
  /** `sending`: aguardando resposta; `failed`: não foi entregue. */
  /** Só no front: `cancelled` = a pessoa clicou em Parar antes da resposta. */
  status?: 'sending' | 'failed' | 'cancelled';
  /** Motivo da falha, já em PT-BR, quando `status === 'failed'`. */
  error?: string;
  /** Tentar de novo pode funcionar? (decide se mostra o botão). */
  retryable?: boolean;
  /** Fila: quando a próxima tentativa automática acontece (epoch ms). Só no front. */
  nextRetryAt?: number;
}

/** Item de contexto enviado por visitante em POST /chat/send. */
export interface ChatHistoryTurn {
  role: 'user' | 'assistant';
  content: string;
}

export interface SendMessageResponse {
  response: string;
  chat_id?: string | null;
  guest: boolean;
  /** Mods de que a pergunta parece tratar mas não estão ligados: o front oferece ligar. */
  suggest_mods?: string[];
}

export interface UpdateProfilePayload {
  username?: string | null;
  avatar_url?: string | null;
  bio?: string | null;
}

export interface FeedbackPayload {
  type: 'bug' | 'feature' | 'general';
  content: string;
  title?: string | null;
}

export interface PixDonationPayload {
  amount: number;
  /** Obrigatório pra visitante (o Mercado Pago exige no Pix); logado usa o da conta. */
  email?: string;
}

export type DonationStatus = 'pending' | 'completed' | 'failed' | 'refunded';

/** Retorno de POST /api/v1/donations/pix. */
export interface PixDonation {
  donation_id: string;
  status: DonationStatus;
  amount: number;
  qr_code: string;
  qr_code_base64: string | null;
  ticket_url: string | null;
  expires_at: string | null;
}

/** Retorno de GET /api/v1/donations/{id}. */
export interface DonationStatusResponse {
  donation_id: string;
  status: DonationStatus;
  amount: number;
}

/** Retorno de GET /api/v1/admin/feedback. */
export interface Feedback {
  id: string;
  user_id: string;
  content: string;
  type: 'bug' | 'feature' | 'general' | string;
  title: string | null;
  status: string;
  created_at: string | null;
  updated_at: string | null;
}

/** Retorno de GET /api/v1/admin/stats — só contadores momentâneos, sem série temporal. */
export interface SystemStats {
  total_users: number;
  total_chats: number;
  total_messages: number;
}

/** Retorno de GET /api/v1/admin/donations. */
export interface Donation {
  id: string | null;
  user_id: string | null;
  amount: number;
  currency: string;
  status: string;
  payment_method: string;
  mp_order_id?: string | null;
  created_at: string | null;
  updated_at?: string | null;
}

/** GET /api/v1/admin/metrics/usage — um ponto por dia (horário de Brasília). */
export interface UsageDay {
  date: string;
  guest_questions: number;
  user_questions: number;
  new_users: number;
  donations_paid: number;
  donations_amount: number;
}

export interface UsageMetrics {
  days: number;
  series: UsageDay[];
  totals: Omit<UsageDay, 'date'>;
}

/** GET /api/v1/admin/metrics/ai */
export interface AIHealthMetrics {
  days: number;
  total_questions: number;
  by_provider: Record<string, number>;
  fallback_count: number;
  fallback_rate: number;
  error_count: number;
  error_rate: number;
  latency_avg_ms: number | null;
  latency_p95_ms: number | null;
  low_context_count: number;
  low_context_rate: number;
  rate_limited: Record<string, number>;
}

/** GET /api/v1/admin/metrics/donations */
export interface DonationMetrics {
  generated: number;
  paid: number;
  conversion_rate: number;
  paid_amount: number;
  avg_ticket: number;
  guest_paid: number;
  user_paid: number;
  by_status: Record<string, number>;
  by_month: Array<{ month: string; paid: number; amount: number }>;
}

/** Filtro de GET /admin/metrics/gaps: lacunas reais, sobre o bot/a conversa, fora do tema. */
export type GapKind = 'gap' | 'conversa' | 'fora';

/** GET /api/v1/admin/metrics/gaps — perguntas sem trecho relevante na base. */
export interface KnowledgeGap {
  created_at: string | null;
  question: string;
  rag_top_score: number | null;
  rag_top_title: string | null;
  is_guest: boolean;
  kind: GapKind;
  /** false = de antes da classificação (pode ser só continuação de conversa) */
  classified: boolean;
  /** a pergunta como foi buscada (reescrita com o contexto da conversa) */
  search_query: string | null;
}

/** Retorno de GET /api/v1/admin/users — mais rico que o `User` de /auth/me. */
export interface AdminUserProfile {
  id: string;
  email: string;
  username: string;
  avatar_url: string | null;
  bio: string | null;
  is_admin: boolean;
  provider: string | null;
  created_at: string;
  last_login: string | null;
  total_messages: number;
  total_sessions: number;
}

// ---------------------------------------------------------------------------
// Erro tipado
// ---------------------------------------------------------------------------

/**
 * Erro devolvido pela API. O back sempre manda
 * `{ detail, code, retryable, error_id? }` (backend/errors.py): `detail` já é
 * uma frase em PT-BR pronta pra mostrar.
 */
export class ApiError extends Error {
  readonly status: number;
  readonly detail: unknown;
  readonly code: string;
  readonly retryable: boolean;
  readonly errorId?: string;
  readonly retryAfter?: number;

  constructor(
    status: number,
    body: { detail?: unknown; code?: string; retryable?: boolean; error_id?: string } | null,
    retryAfter?: number,
  ) {
    super(ApiError.toMessage(status, body?.detail));
    this.name = 'ApiError';
    this.status = status;
    this.detail = body?.detail ?? null;
    this.code = body?.code ?? ApiError.defaultCode(status);
    this.retryable = body?.retryable ?? (status >= 500 || status === 429);
    this.errorId = body?.error_id;
    this.retryAfter = retryAfter;
  }

  private static defaultCode(status: number): string {
    if (status === 429) return 'rate_limited';
    if (status >= 500) return 'unavailable';
    return 'error';
  }

  private static toMessage(status: number, detail: unknown): string {
    if (typeof detail === 'string' && detail.trim()) return detail;
    if (Array.isArray(detail) && detail.length > 0) {
      const first = detail[0] as { msg?: string };
      if (first?.msg) return first.msg;
    }
    if (status === 429) return 'Muitas requisições. Tente novamente em instantes.';
    if (status >= 500) return 'O servidor teve um problema. Tente de novo em alguns segundos.';
    return `Erro ${status} na requisição`;
  }
}

/** A pessoa clicou em "Parar": não é erro, não mostra mensagem de falha. */
export class CancelledError extends Error {
  constructor() {
    super('Cancelada');
    this.name = 'CancelledError';
  }
}

/**
 * A requisição nem chegou a ter resposta do servidor.
 * - `offline`: o aparelho está sem internet;
 * - `timeout`: o servidor não respondeu a tempo (pode estar acordando);
 * - `unreachable`: conexão recusada/caiu (servidor reiniciando, fora do ar).
 * Sempre vale tentar de novo.
 */
export class NetworkError extends Error {
  readonly kind: 'offline' | 'timeout' | 'unreachable';
  readonly retryable = true;

  constructor(kind: NetworkError['kind']) {
    super(kind);
    this.name = 'NetworkError';
    this.kind = kind;
  }
}

async function toApiError(response: Response): Promise<ApiError> {
  let body = null;
  try {
    body = await response.json();
  } catch {
    // corpo vazio ou não-JSON (ex.: página de erro do proxy)
  }
  const retryAfter = response.headers.get('Retry-After');
  return new ApiError(response.status, body, retryAfter ? Number(retryAfter) : undefined);
}

/** fetch com timeout e erro de rede classificado. `signal` (opcional) é o
 * "Parar" de quem chamou: abortar por ele vira CancelledError, não falha. */
async function fetchWithTimeout(
  url: string,
  init: RequestInit,
  timeoutMs: number,
  signal?: AbortSignal,
): Promise<Response> {
  if (signal?.aborted) throw new CancelledError();
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  const onCancel = () => controller.abort();
  signal?.addEventListener('abort', onCancel);
  try {
    return await fetch(url, { ...init, signal: controller.signal });
  } catch (e) {
    if (signal?.aborted) throw new CancelledError();
    if (controller.signal.aborted) throw new NetworkError('timeout');
    if (typeof navigator !== 'undefined' && navigator.onLine === false) {
      throw new NetworkError('offline');
    }
    throw new NetworkError('unreachable');
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener('abort', onCancel);
  }
}

// Padrão pra chamadas comuns. O envio de mensagem tem mais folga: LLM principal
// (até 25s) + fallback (até 25s) + o servidor acordando no plano free.
const DEFAULT_TIMEOUT_MS = 30_000;
const SEND_TIMEOUT_MS = 90_000;

// ---------------------------------------------------------------------------
// Cliente
// ---------------------------------------------------------------------------

class ApiService {
  private readonly baseUrl = `${API_BASE_URL}${API_PREFIX}`;

  /** Header Authorization a partir da sessão do Supabase (ou vazio p/ visitante). */
  private async authHeader(): Promise<Record<string, string>> {
    const { data } = await supabase.auth.getSession();
    const token = data.session?.access_token;
    return token ? { Authorization: `Bearer ${token}` } : {};
  }

  private async request<T>(
    path: string,
    init: RequestInit = {},
    timeoutMs = DEFAULT_TIMEOUT_MS,
    signal?: AbortSignal,
  ): Promise<T> {
    const response = await fetchWithTimeout(
      `${this.baseUrl}${path}`,
      {
        ...init,
        headers: {
          'Content-Type': 'application/json',
          ...(await this.authHeader()),
          ...init.headers,
        },
      },
      timeoutMs,
      signal,
    );

    if (!response.ok) throw await toApiError(response);

    if (response.status === 204) return undefined as T;
    return response.json() as Promise<T>;
  }

  // ---- Conta do usuário (todas exigem sessão) --------------------------------

  getCurrentUser(): Promise<User> {
    return this.request<User>('/auth/me');
  }

  updateProfile(payload: UpdateProfilePayload): Promise<User> {
    return this.request<User>('/auth/profile', {
      method: 'PUT',
      body: JSON.stringify(payload),
    });
  }

  async uploadAvatar(file: File): Promise<{ avatar_url: string }> {
    const form = new FormData();
    form.append('file', file);

    // multipart: deixa o browser definir o Content-Type (com boundary).
    const response = await fetchWithTimeout(
      `${this.baseUrl}/auth/avatar`,
      { method: 'POST', headers: await this.authHeader(), body: form },
      60_000,
    );
    if (!response.ok) throw await toApiError(response);
    return response.json();
  }

  sendFeedback(payload: FeedbackPayload): Promise<unknown> {
    // Público: visitante também envia (sem token o back registra sem autor).
    return this.request('/feedback', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  // ---- Doações (visitante ou logado) ----------------------------------------

  createPixDonation(payload: PixDonationPayload): Promise<PixDonation> {
    return this.request<PixDonation>('/donations/pix', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  getDonationStatus(donationId: string): Promise<DonationStatusResponse> {
    return this.request<DonationStatusResponse>(`/donations/${encodeURIComponent(donationId)}`);
  }

  // ---- Chat ----------------------------------------------------------------

  /**
   * POST /api/v1/chat/send.
   * - Sem sessão (visitante): resposta efêmera, sujeita a rate limit (429 +
   *   Retry-After). Passe `history` para dar contexto da conversa.
   * - Com sessão: cria um chat novo ou continua `chatId`; o back persiste.
   */
  sendMessage(
    message: string,
    chatId?: string | null,
    history?: ChatHistoryTurn[] | null,
    clientId?: string,
    signal?: AbortSignal,
    mods?: readonly string[],
  ): Promise<SendMessageResponse> {
    return this.request<SendMessageResponse>(
      '/chat/send',
      {
        method: 'POST',
        body: JSON.stringify({
          message,
          chat_id: chatId ?? null,
          history: history ?? null,
          client_id: clientId ?? null,
          // mods do "Meu jogo"; o back salva na conversa (logado). undefined
          // some do JSON = o back usa os já salvos na conversa.
          mods,
        }),
      },
      SEND_TIMEOUT_MS,
      signal,
    );
  }

  /**
   * POST /chat/cancel — avisa o back que a pessoa clicou em "Parar": ele
   * interrompe a geração e não deixa a resposta no histórico (ou apaga, se já
   * tinha salvo). `keepalive` pra sair mesmo se a página fechar em seguida.
   */
  /**
   * POST /api/v1/chat/edit — (logado) troca a pergunta `target` pelo texto novo,
   * apaga o que vinha depois e devolve a resposta nova. O back só altera o banco
   * depois que a resposta existe; idempotente por `clientId`.
   */
  editMessage(
    chatId: string,
    target: { messageId?: string; clientId?: string },
    message: string,
    clientId: string,
    signal?: AbortSignal,
    mods?: readonly string[],
  ): Promise<SendMessageResponse> {
    return this.request<SendMessageResponse>(
      '/chat/edit',
      {
        method: 'POST',
        body: JSON.stringify({
          chat_id: chatId,
          message,
          client_id: clientId,
          message_id: target.messageId ?? null,
          target_client_id: target.clientId ?? null,
          mods,
        }),
      },
      SEND_TIMEOUT_MS,
      signal,
    );
  }

  async cancelSend(clientId: string): Promise<void> {
    await this.request<void>('/chat/cancel', {
      method: 'POST',
      body: JSON.stringify({ client_id: clientId }),
      keepalive: true,
    });
  }

  /**
   * GET /health — chamado ao abrir o site só pra "acordar" o back (o plano free
   * do Render dorme depois de 15 min parado e leva ~30-60s pra subir). Assim a
   * primeira pergunta da pessoa não paga esse tempo sozinha.
   */
  async ping(): Promise<void> {
    try {
      await fetchWithTimeout(`${API_BASE_URL}/health`, {}, 70_000);
    } catch {
      // só aquecimento; erro aqui não importa
    }
  }

  /**
   * POST /api/v1/chat/import — salva na conta a conversa feita como visitante
   * (2 a 40 mensagens), logo depois do login/cadastro. Vira um chat novo.
   * Idempotente por `importId`: repetir devolve o mesmo chat.
   */
  importGuestChat(
    importId: string,
    messages: ChatHistoryTurn[],
  ): Promise<{ chat_id: string; title: string }> {
    return this.request<{ chat_id: string; title: string }>('/chat/import', {
      method: 'POST',
      body: JSON.stringify({ import_id: importId, messages }),
    });
  }

  getChatHistory(): Promise<ChatHistory[]> {
    return this.request<ChatHistory[]>('/chat/history');
  }

  /**
   * GET /api/v1/chat/suggestions — público, sempre devolve 4 strings.
   * Cacheado no back por até 24h, então pode chamar à vontade (ex: no mount
   * da tela de chat vazio) sem custo/latência extra na maioria das vezes.
   */
  getSuggestions(): Promise<{ suggestions: string[] }> {
    return this.request<{ suggestions: string[] }>('/chat/suggestions');
  }

  getChatMessages(chatId: string): Promise<Message[]> {
    return this.request<Message[]>(`/chat/messages/${chatId}`);
  }

  deleteChat(chatId: string): Promise<void> {
    return this.request<void>(`/chat/history/${chatId}`, { method: 'DELETE' });
  }

  /**
   * PATCH /api/v1/chat/history/{chat_id} — ainda não existe no back-end
   * (confirmado em 2026-12-01, só tem GET/DELETE em /chat/history/{chat_id}).
   * Contrato esperado: body `{ title: string }`, devolve o `ChatHistory`
   * atualizado (ou pelo menos `{ id, title }`). Até existir, essa chamada
   * dá 404 — a UI trata o erro com um toast, não quebra.
   */
  /** PATCH /chat/history/{id} só com `mods`: grava o "Meu jogo" da conversa na hora. */
  updateChatMods(chatId: string, mods: readonly string[]): Promise<ChatHistory> {
    return this.request<ChatHistory>(`/chat/history/${chatId}`, {
      method: 'PATCH',
      body: JSON.stringify({ mods }),
    });
  }

  renameChat(chatId: string, title: string): Promise<ChatHistory> {
    return this.request<ChatHistory>(`/chat/history/${chatId}`, {
      method: 'PATCH',
      body: JSON.stringify({ title }),
    });
  }

  // ---- Admin (exige sessão + is_admin) --------------------------------------

  getAdminStats(): Promise<SystemStats> {
    return this.request<SystemStats>('/admin/stats');
  }

  getAdminUsers(limit = 100): Promise<AdminUserProfile[]> {
    return this.request<AdminUserProfile[]>(`/admin/users?limit=${limit}`);
  }

  getAdminDonations(limit = 100): Promise<Donation[]> {
    return this.request<Donation[]>(`/admin/donations?limit=${limit}`);
  }

  getAdminUsageMetrics(days: number): Promise<UsageMetrics> {
    return this.request<UsageMetrics>(`/admin/metrics/usage?days=${days}`);
  }

  getAdminAIMetrics(days: number): Promise<AIHealthMetrics> {
    return this.request<AIHealthMetrics>(`/admin/metrics/ai?days=${days}`);
  }

  getAdminDonationMetrics(): Promise<DonationMetrics> {
    return this.request<DonationMetrics>('/admin/metrics/donations');
  }

  getAdminKnowledgeGaps(days: number, kind: GapKind = 'gap', limit = 50): Promise<KnowledgeGap[]> {
    return this.request<KnowledgeGap[]>(
      `/admin/metrics/gaps?days=${days}&limit=${limit}&kind=${kind}`,
    );
  }

  getAdminFeedback(status?: string): Promise<Feedback[]> {
    const query = status ? `?status=${encodeURIComponent(status)}` : '';
    return this.request<Feedback[]>(`/admin/feedback${query}`);
  }

  /** `status` vai na query string (não no corpo) — contrato do back. */
  updateFeedbackStatus(
    feedbackId: string,
    status: string,
  ): Promise<{ status: string; feedback_id: string }> {
    return this.request(`/admin/feedback/${feedbackId}?status=${encodeURIComponent(status)}`, {
      method: 'PUT',
    });
  }
}

export const apiService = new ApiService();
