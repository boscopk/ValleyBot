import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';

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
    onError: () => toast.error('Erro ao excluir a conversa.'),
  });
}
