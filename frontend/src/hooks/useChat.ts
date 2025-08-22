import { useState, useCallback } from 'react';
import { apiService, Message, ChatHistory, SendMessageResponse } from '@/services/api';
import { toast } from 'sonner';
import { useAuth } from '@/contexts/AuthContext';

export const useChat = () => {
  const [messages, setMessages] = useState<Message[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [currentChatId, setCurrentChatId] = useState<string | null>(null);
  const { isAuthenticated } = useAuth();

  const sendMessage = useCallback(async (content: string): Promise<SendMessageResponse> => {
    setIsLoading(true);
    
    // Adicionar mensagem do usuário imediatamente
    const userMessage: Message = {
      id: Date.now().toString(),
      role: 'user',
      content,
      created_at: new Date().toISOString()
    };
    
    setMessages(prev => [...prev, userMessage]);

    try {
      const response = await apiService.sendMessage(content, currentChatId || undefined);
      
      // Adicionar resposta do assistente
      const assistantMessage: Message = {
        id: (Date.now() + 1).toString(),
        role: 'assistant',
        content: response.response,
        created_at: new Date().toISOString()
      };
      
      setMessages(prev => [...prev, assistantMessage]);
      
      // Atualizar chat_id se necessário
      if (response.chat_id && response.chat_id !== currentChatId) {
        setCurrentChatId(response.chat_id);
      }
      
      return response;
    } catch (error) {
      toast.error('Erro ao enviar mensagem');
      // Remover mensagem do usuário em caso de erro
      setMessages(prev => prev.slice(0, -1));
      throw error;
    } finally {
      setIsLoading(false);
    }
  }, [currentChatId]);

  const loadChatMessages = useCallback(async (chatId: string) => {
    if (!isAuthenticated) return;
    
    try {
      const chatMessages = await apiService.getChatMessages(chatId);
      setMessages(chatMessages);
      setCurrentChatId(chatId);
    } catch (error) {
      toast.error('Erro ao carregar mensagens');
    }
  }, [isAuthenticated]);

  const startNewChat = useCallback(() => {
    setMessages([]);
    setCurrentChatId(null);
  }, []);

  const clearMessages = useCallback(() => {
    setMessages([]);
  }, []);

  return {
    messages,
    isLoading,
    currentChatId,
    sendMessage,
    loadChatMessages,
    startNewChat,
    clearMessages
  };
};

export const useChatHistory = () => {
  const [chatHistory, setChatHistory] = useState<ChatHistory[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const { isAuthenticated } = useAuth();

  const loadChatHistory = useCallback(async () => {
    if (!isAuthenticated) return;
    
    setIsLoading(true);
    try {
      const history = await apiService.getChatHistory();
      setChatHistory(history);
    } catch (error) {
      toast.error('Erro ao carregar histórico');
    } finally {
      setIsLoading(false);
    }
  }, [isAuthenticated]);

  const deleteChat = useCallback(async (chatId: string) => {
    try {
      await apiService.deleteChat(chatId);
      setChatHistory(prev => prev.filter(chat => chat.id !== chatId));
      toast.success('Chat excluído com sucesso');
    } catch (error) {
      toast.error('Erro ao excluir chat');
    }
  }, []);

  return {
    chatHistory,
    isLoading,
    loadChatHistory,
    deleteChat
  };
};