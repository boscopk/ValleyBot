import { useMutation } from '@tanstack/react-query';
import { toast } from 'sonner';
import { apiService, DonationPayload, FeedbackPayload, UpdateProfilePayload } from '@/services/api';
import { useAuth } from '@/contexts/AuthContext';

/**
 * `user` mora no AuthContext (não no cache do Query), então as mutações de
 * perfil só chamam o back e pedem pro contexto recarregar o `/auth/me`.
 */
export function useUpdateProfile() {
  const { refreshProfile } = useAuth();
  return useMutation({
    mutationFn: (payload: UpdateProfilePayload) => apiService.updateProfile(payload),
    onSuccess: async () => {
      await refreshProfile();
      toast.success('Perfil atualizado!');
    },
    onError: () => toast.error('Erro ao atualizar o perfil.'),
  });
}

export function useUploadAvatar() {
  const { refreshProfile } = useAuth();
  return useMutation({
    mutationFn: (file: File) => apiService.uploadAvatar(file),
    onSuccess: async () => {
      await refreshProfile();
      toast.success('Foto atualizada!');
    },
    onError: () => toast.error('Erro ao enviar a foto.'),
  });
}

export function useSendFeedback() {
  return useMutation({
    mutationFn: (payload: FeedbackPayload) => apiService.sendFeedback(payload),
    onSuccess: () => toast.success('Feedback enviado, obrigado!'),
    onError: () => toast.error('Erro ao enviar o feedback.'),
  });
}

export function useSendDonation() {
  return useMutation({
    mutationFn: (payload: DonationPayload) => apiService.sendDonation(payload),
    onSuccess: () => toast.success('Doação registrada, obrigado pelo apoio!'),
    onError: () => toast.error('Erro ao registrar a doação.'),
  });
}
