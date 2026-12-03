import { useMutation, useQuery } from '@tanstack/react-query';
import { apiService, ApiError, PixDonationPayload } from '@/services/api';
import { qk } from '@/lib/queryKeys';
import { describeError } from '@/lib/errors';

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
  return describeError(error, 'Não foi possível gerar o Pix agora. Tente de novo em instantes.');
}
