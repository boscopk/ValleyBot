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
  donationStatus: (id: string) => ['donations', 'status', id] as const,
};
