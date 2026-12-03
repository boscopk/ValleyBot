import type { Message } from '@/services/api';

/** Pergunta que dá pra editar: já respondida, e o back sabe achar (id do banco,
 * ou client_id das mensagens desta sessão). Visitante edita tudo (é local). */
export const canEditMessage = (m: Message, guest: boolean) =>
  m.role === 'user' && !m.status && (guest || !m.id.startsWith('local-') || !!m.client_id);
