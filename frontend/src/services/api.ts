const API_BASE_URL = 'http://localhost:8000';

// Types
export interface User {
  id: string;
  email: string;
  username: string;
  created_at: string;
  is_admin: boolean;
  avatar_url?: string;
}

export interface ChatHistory {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
  last_message?: string;
}

export interface Message {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  created_at: string;
}

export interface LoginResponse {
  access_token: string;
  token_type: string;
}

export interface SendMessageResponse {
  response: string;
  chat_id?: string;
  guest: boolean;
}

class ApiService {
  private baseUrl = API_BASE_URL;
  
  private getHeaders(): HeadersInit {
    const token = localStorage.getItem('access_token');
    return {
      'Content-Type': 'application/json',
      ...(token && { 'Authorization': `Bearer ${token}` })
    };
  }

  // Auth
  async register(email: string, username: string, password: string): Promise<User> {
    const response = await fetch(`${this.baseUrl}/auth/register`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, username, password })
    });
    
    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Erro ao registrar');
    }
    
    return response.json();
  }

  async login(email: string, password: string): Promise<LoginResponse> {
    const formData = new FormData();
    formData.append('username', email);
    formData.append('password', password);

    const response = await fetch(`${this.baseUrl}/auth/login`, {
      method: 'POST',
      body: formData
    });
    
    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Erro ao fazer login');
    }
    
    return response.json();
  }

  async getCurrentUser(): Promise<User> {
    const response = await fetch(`${this.baseUrl}/auth/me`, {
      headers: this.getHeaders()
    });
    
    if (!response.ok) {
      throw new Error('Erro ao obter usuário');
    }
    
    return response.json();
  }

  // Chat
  async sendMessage(message: string, chatId?: string): Promise<SendMessageResponse> {
    const response = await fetch(`${this.baseUrl}/chat/send`, {
      method: 'POST',
      headers: this.getHeaders(),
      body: JSON.stringify({ message, chat_id: chatId })
    });
    
    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Erro ao enviar mensagem');
    }
    
    return response.json();
  }

  async getChatHistory(): Promise<ChatHistory[]> {
    const response = await fetch(`${this.baseUrl}/chat/history`, {
      headers: this.getHeaders()
    });
    
    if (!response.ok) {
      throw new Error('Erro ao obter histórico');
    }
    
    return response.json();
  }

  async getChatMessages(chatId: string): Promise<Message[]> {
    const response = await fetch(`${this.baseUrl}/chat/messages/${chatId}`, {
      headers: this.getHeaders()
    });
    
    if (!response.ok) {
      throw new Error('Erro ao obter mensagens');
    }
    
    return response.json();
  }

  async deleteChat(chatId: string): Promise<void> {
    const response = await fetch(`${this.baseUrl}/chat/history/${chatId}`, {
      method: 'DELETE',
      headers: this.getHeaders()
    });
    
    if (!response.ok) {
      throw new Error('Erro ao deletar chat');
    }
  }
}

export const apiService = new ApiService();