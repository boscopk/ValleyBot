/** Chaves centralizadas do TanStack Query. */
export const qk = {
  chatHistory: ['chat', 'history'] as const,
  chatMessages: (chatId: string) => ['chat', 'messages', chatId] as const,
  profile: ['auth', 'me'] as const,
  suggestions: ['chat', 'suggestions'] as const,
  adminFeedback: (status?: string) => ['admin', 'feedback', status ?? 'all'] as const,
};
