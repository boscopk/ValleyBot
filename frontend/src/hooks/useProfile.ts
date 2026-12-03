import { useMutation } from '@tanstack/react-query';
import { toast } from 'sonner';
import { apiService, FeedbackPayload, UpdateProfilePayload } from '@/services/api';
import { describeError } from '@/lib/errors';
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
    onError: (e) => toast.error(describeError(e, 'Não foi possível atualizar o perfil.')),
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
    onError: (e) => toast.error(describeError(e, 'Não foi possível enviar a foto.')),
  });
}

export function useSendFeedback() {
  return useMutation({
    mutationFn: (payload: FeedbackPayload) => apiService.sendFeedback(payload),
    onSuccess: () => toast.success('Feedback enviado, obrigado!'),
    onError: (e) => toast.error(describeError(e, 'Não foi possível enviar o feedback.')),
  });
}
