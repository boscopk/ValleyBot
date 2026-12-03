import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';
import { describeError } from '@/lib/errors';

import { apiService, ChatHistory } from '@/services/api';
import { useAuth } from '@/contexts/AuthContext';
import { qk } from '@/lib/queryKeys';

// A conversa ativa (mensagens, envio) mora em src/contexts/ChatContext.tsx —
// precisa sobreviver à troca de rota entre "/" e "/chat/:chatId", então não
// pode ser estado local da página. Ver o comentário lá para o porquê.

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
    onError: (e) => toast.error(describeError(e, 'Não foi possível excluir a conversa.')),
  });
}

/**
 * Sugestões da tela de chat vazio. Público (sem gate de auth) e cacheado
 * 24h no back — staleTime alto aqui evita rebuscar à toa a cada troca de
 * conversa; falha na query não quebra nada, o componente cai pro fallback
 * fixo local (ver ChatEmptyState).
 */
export function useSuggestions() {
  return useQuery({
    queryKey: qk.suggestions,
    queryFn: () => apiService.getSuggestions(),
    staleTime: 1000 * 60 * 60,
    retry: false,
  });
}

/** @see ApiService.renameChat — precisa do PATCH /chat/history/{id} no back. */
export function useRenameChat() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, title }: { id: string; title: string }) =>
      apiService.renameChat(id, title),
    onSuccess: (_data, { id, title }) => {
      queryClient.setQueryData<ChatHistory[]>(qk.chatHistory, (prev) =>
        (prev ?? []).map((c) => (c.id === id ? { ...c, title } : c)),
      );
    },
    onError: (e) => toast.error(describeError(e, 'Não foi possível renomear a conversa.')),
  });
}
