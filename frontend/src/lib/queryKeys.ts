/** Chaves centralizadas do TanStack Query. */
export const qk = {
  chatHistory: ['chat', 'history'] as const,
  chatMessages: (chatId: string) => ['chat', 'messages', chatId] as const,
  profile: ['auth', 'me'] as const,
  suggestions: ['chat', 'suggestions'] as const,
  adminFeedback: (status?: string) => ['admin', 'feedback', status ?? 'all'] as const,
  adminStats: ['admin', 'stats'] as const,
  adminUsers: ['admin', 'users'] as const,
  adminDonations: ['admin', 'donations'] as const,
  adminUsageMetrics: (days: number) => ['admin', 'metrics', 'usage', days] as const,
  adminAIMetrics: (days: number) => ['admin', 'metrics', 'ai', days] as const,
  adminDonationMetrics: ['admin', 'metrics', 'donations'] as const,
  adminGaps: (days: number, kind: string) => ['admin', 'metrics', 'gaps', days, kind] as const,
  donationStatus: (id: string) => ['donations', 'status', id] as const,
};
