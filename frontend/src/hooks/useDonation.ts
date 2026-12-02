import { useMutation, useQuery } from '@tanstack/react-query';
import { apiService, ApiError, PixDonationPayload } from '@/services/api';
import { qk } from '@/lib/queryKeys';

export function useCreatePixDonation() {
  return useMutation({
    mutationFn: (payload: PixDonationPayload) => apiService.createPixDonation(payload),
  });
}

/**
 * Consulta o status a cada 4s enquanto estiver pendente. O backend confere o
 * pagamento no Mercado Pago a cada consulta, então funciona mesmo sem webhook.
 */
export function useDonationStatus(donationId: string | null) {
  return useQuery({
    queryKey: qk.donationStatus(donationId ?? ''),
    queryFn: () => apiService.getDonationStatus(donationId as string),
    enabled: !!donationId,
    refetchInterval: (query) =>
      !query.state.data || query.state.data.status === 'pending' ? 4000 : false,
    refetchIntervalInBackground: true,
    retry: 2,
  });
}

export function donationErrorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    if (typeof error.detail === 'string') return error.detail;
    if (error.status === 422) return 'Confira o valor e o e-mail.';
    if (error.status === 429) return 'Muitas cobranças geradas. Tente de novo mais tarde.';
  }
  return 'Não foi possível gerar o Pix agora. Tente de novo em instantes.';
}
