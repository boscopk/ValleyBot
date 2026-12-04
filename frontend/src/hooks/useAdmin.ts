import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';
import { describeError } from '@/lib/errors';

import { apiService, Feedback, type GapKind } from '@/services/api';
import { useAuth } from '@/contexts/AuthContext';
import { qk } from '@/lib/queryKeys';

/** Lista de feedbacks do painel admin. Só busca se a sessão for de admin. */
export function useAdminFeedback(status?: string) {
  const { user } = useAuth();
  return useQuery({
    queryKey: qk.adminFeedback(status),
    queryFn: () => apiService.getAdminFeedback(status),
    enabled: !!user?.is_admin,
  });
}

/** Contadores gerais do momento (a série por dia vem de useAdminUsageMetrics). */
export function useAdminStats() {
  const { user } = useAuth();
  return useQuery({
    queryKey: qk.adminStats,
    queryFn: () => apiService.getAdminStats(),
    enabled: !!user?.is_admin,
  });
}

export function useAdminUsers() {
  const { user } = useAuth();
  return useQuery({
    queryKey: qk.adminUsers,
    queryFn: () => apiService.getAdminUsers(),
    enabled: !!user?.is_admin,
  });
}

export function useAdminDonations() {
  const { user } = useAuth();
  return useQuery({
    queryKey: qk.adminDonations,
    queryFn: () => apiService.getAdminDonations(),
    enabled: !!user?.is_admin,
  });
}

export function useUpdateFeedbackStatus() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) =>
      apiService.updateFeedbackStatus(id, status),
    onSuccess: (_data, { id, status }) => {
      // Atualiza qualquer lista de feedback já em cache (todas as variações
      // de filtro por status), sem esperar um novo fetch.
      queryClient.setQueriesData<Feedback[]>({ queryKey: ['admin', 'feedback'] }, (prev) =>
        prev?.map((f) => (f.id === id ? { ...f, status } : f)),
      );
      toast.success('Status atualizado.');
    },
    onError: (e) => toast.error(describeError(e, 'Não foi possível atualizar o status.')),
  });
}

// ---- Métricas (página /admin/metricas) -------------------------------------

export function useAdminUsageMetrics(days: number) {
  const { user } = useAuth();
  return useQuery({
    queryKey: qk.adminUsageMetrics(days),
    queryFn: () => apiService.getAdminUsageMetrics(days),
    enabled: !!user?.is_admin,
  });
}

export function useAdminAIMetrics(days: number) {
  const { user } = useAuth();
  return useQuery({
    queryKey: qk.adminAIMetrics(days),
    queryFn: () => apiService.getAdminAIMetrics(days),
    enabled: !!user?.is_admin,
  });
}

export function useAdminDonationMetrics() {
  const { user } = useAuth();
  return useQuery({
    queryKey: qk.adminDonationMetrics,
    queryFn: () => apiService.getAdminDonationMetrics(),
    enabled: !!user?.is_admin,
  });
}

export function useAdminKnowledgeGaps(days: number, kind: GapKind = 'gap') {
  const { user } = useAuth();
  return useQuery({
    queryKey: qk.adminGaps(days, kind),
    queryFn: () => apiService.getAdminKnowledgeGaps(days, kind),
    enabled: !!user?.is_admin,
  });
}
