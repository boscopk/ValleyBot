'use client';

import { useState, useRef, useEffect } from 'react';
import Image from 'next/image';
import ReactMarkdown from 'react-markdown';

interface Message {
  role: 'user' | 'assistant';
  content: string;
  timestamp?: Date;
}

interface ChatHistory {
  id: number;
  title: string;
  season: string;
  day: number;
  lastMessage: string;
}

export default function Home() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const chatContainerRef = useRef<HTMLDivElement>(null);
  const [chatHistory, setChatHistory] = useState<ChatHistory[]>([]);
  const [currentChatId, setCurrentChatId] = useState<number | null>(null);

  // Carregar histórico do localStorage
  useEffect(() => {
    // Carregar histórico de chats
    const savedHistory = localStorage.getItem('chatHistory');
    if (savedHistory) {
      try {
        const parsedHistory = JSON.parse(savedHistory);
        if (Array.isArray(parsedHistory) && parsedHistory.length > 0) {
          setChatHistory(parsedHistory);
        }
      } catch (error) {
        console.error('Erro ao carregar histórico:', error);
      }
    }

    // Carregar último chat ativo
    const lastChatId = localStorage.getItem('currentChatId');
    if (lastChatId) {
      try {
        const chatId = parseInt(lastChatId);
        setCurrentChatId(chatId);
        
        // Carregar mensagens do chat atual
        const chatMessages = localStorage.getItem(`chat_${chatId}`);
        if (chatMessages) {
          const parsedMessages = JSON.parse(chatMessages);
          if (Array.isArray(parsedMessages)) {
            // Converter timestamps de string para Date
            const messagesWithDates = parsedMessages.map((msg: any) => ({
              ...msg,
              timestamp: msg.timestamp ? new Date(msg.timestamp) : new Date()
            }));
            setMessages(messagesWithDates);
          }
        }
      } catch (error) {
        console.error('Erro ao carregar chat atual:', error);
      }
    }
  }, []);

  // Salvar mensagens quando mudarem
  useEffect(() => {
    if (currentChatId && messages.length > 0) {
      localStorage.setItem(`chat_${currentChatId}`, JSON.stringify(messages));
    }
  }, [messages, currentChatId]);

  // Salvar histórico quando mudar
  useEffect(() => {
    if (chatHistory.length > 0) {
      localStorage.setItem('chatHistory', JSON.stringify(chatHistory));
    }
  }, [chatHistory]);

  // Salvar chat atual quando mudar
  useEffect(() => {
    if (currentChatId) {
      localStorage.setItem('currentChatId', currentChatId.toString());
    }
  }, [currentChatId]);

  // Carregar histórico do chat
  useEffect(() => {
    const fetchChatHistory = async () => {
      try {
        const response = await fetch('http://localhost:5000/history');
        if (response.ok) {
          const data = await response.json();
          if (data.history && Array.isArray(data.history)) {
            // Converter o histórico para o formato de mensagens
            const historyMessages: Message[] = [];
            
            data.history.forEach((item: any) => {
              if (item.user_message) {
                historyMessages.push({
                  role: 'user',
                  content: item.user_message,
                  timestamp: new Date(item.timestamp)
                });
              }
              if (item.assistant_message) {
                historyMessages.push({
                  role: 'assistant',
                  content: item.assistant_message,
                  timestamp: new Date(item.timestamp)
                });
              }
            });
            
            if (historyMessages.length > 0) {
              setMessages(historyMessages);
            }
          }
        }
      } catch (error) {
        console.error('Erro ao carregar histórico:', error);
      }
    };
    
    fetchChatHistory();
  }, []);

  // Scroll para a última mensagem
  useEffect(() => {
    if (chatContainerRef.current) {
      chatContainerRef.current.scrollTop = chatContainerRef.current.scrollHeight;
    }
  }, [messages]);

  const sendMessage = async (content: string) => {
    try {
      setIsLoading(true);
      
      // Adiciona mensagem do usuário
      const userMessage: Message = {
        role: 'user',
        content: content.trim(),
        timestamp: new Date()
      };
      setMessages(prev => [...prev, userMessage]);
      
      // Faz a requisição para o backend
      const response = await fetch('http://localhost:5000/chat', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ message: content.trim() })
      });

      if (!response.ok) {
        throw new Error('Erro na resposta do servidor');
      }

      const data = await response.json();
      
      // Adiciona resposta do assistente
      const assistantMessage: Message = {
        role: 'assistant',
        content: data.response,
        timestamp: new Date()
      };
      setMessages(prev => [...prev, assistantMessage]);
      
    } catch (error) {
      console.error('Erro:', error);
      // Adiciona mensagem de erro
      const errorMessage: Message = {
        role: 'assistant',
        content: 'Desculpe, tive um problema ao processar sua mensagem. Pode tentar novamente?',
        timestamp: new Date()
      };
      setMessages(prev => [...prev, errorMessage]);
    } finally {
      setIsLoading(false);
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || isLoading) return;
    
    sendMessage(input);
    setInput('');
  };

  const handleKeyPress = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit(e);
    }
  };

  const toggleSidebar = () => {
    setSidebarCollapsed(prev => !prev);
  };

  const getSeasonEmoji = (season: string) => {
    switch (season) {
      case 'spring': return '🌸';
      case 'summer': return '☀️';
      case 'fall': return '🍁';
      case 'winter': return '❄️';
      default: return '🌸';
    }
  };

  const handleNewChat = () => {
    // Criar um novo ID para o chat
    const newChatId = Date.now();
    
    // Adicionar a conversa atual ao histórico se houver mensagens
    if (messages.length > 0 && currentChatId) {
      const lastUserMessage = messages.filter(m => m.role === 'user').pop();
      if (lastUserMessage) {
        // Atualizar o chat atual no histórico
        const updatedHistory = chatHistory.map(chat => 
          chat.id === currentChatId 
            ? {
                ...chat,
                lastMessage: lastUserMessage.content
              }
            : chat
        );
        
        setChatHistory(updatedHistory);
      }
    }
    
    // Criar novo chat
    const newHistoryItem: ChatHistory = {
      id: newChatId,
      title: "Nova Conversa",
      season: ['spring', 'summer', 'fall', 'winter'][Math.floor(Math.random() * 4)],
      day: Math.floor(Math.random() * 28) + 1,
      lastMessage: "Iniciar conversa"
    };
    
    setChatHistory(prev => [newHistoryItem, ...prev]);
    setCurrentChatId(newChatId);
    setMessages([]);
    
    // Rolar para o topo se necessário
    if (chatContainerRef.current) {
      chatContainerRef.current.scrollTop = 0;
    }
  };

  const loadChat = (chatId: number) => {
    // Salvar mensagens do chat atual antes de mudar
    if (currentChatId && messages.length > 0) {
      localStorage.setItem(`chat_${currentChatId}`, JSON.stringify(messages));
    }
    
    // Carregar mensagens do chat selecionado
    const chatMessages = localStorage.getItem(`chat_${chatId}`);
    if (chatMessages) {
      try {
        const parsedMessages = JSON.parse(chatMessages);
        if (Array.isArray(parsedMessages)) {
          // Converter timestamps de string para Date
          const messagesWithDates = parsedMessages.map((msg: any) => ({
            ...msg,
            timestamp: msg.timestamp ? new Date(msg.timestamp) : new Date()
          }));
          setMessages(messagesWithDates);
        } else {
          setMessages([]);
        }
      } catch (error) {
        console.error('Erro ao carregar mensagens:', error);
        setMessages([]);
      }
    } else {
      setMessages([]);
    }
    
    setCurrentChatId(chatId);
  };

  return (
    <div className={`app-container ${sidebarCollapsed ? "sidebar-collapsed" : ""}`}>
      <aside className={`sidebar ${sidebarCollapsed ? "collapsed" : ""}`}>
        <button 
          className="sidebar-toggle" 
          onClick={toggleSidebar} 
          title={sidebarCollapsed ? "Expandir" : "Recolher"}
        >
          <Image
            src="/images/chevron.svg"
            alt={sidebarCollapsed ? "Expandir" : "Recolher"}
            width={20}
            height={20}
            className="sidebar-toggle-icon"
          />
        </button>
        
        {!sidebarCollapsed && (
          <>
            <div className="sidebar-header">
              <Image
                src="/images/junimo.png"
                alt="Junimo"
                width={32}
                height={32}
                className="junimo-icon"
              />
              <h1>Valley Bot</h1>
            </div>
            
            <div className="chat-history">
              <h2>Histórico</h2>
              {chatHistory.length === 0 ? (
                <div className="empty-history">
                  Nenhuma conversa ainda. Comece uma nova!
                </div>
              ) : (
                chatHistory.map((chat) => (
                  <div 
                    key={chat.id} 
                    className={`history-item ${currentChatId === chat.id ? 'active' : ''}`}
                    onClick={() => loadChat(chat.id)}
                  >
                    <div className="season-indicator">
                      {getSeasonEmoji(chat.season)} Dia {chat.day}
                    </div>
                    <div className="history-title">{chat.title}</div>
                    <div className="history-preview">{chat.lastMessage}</div>
                  </div>
                ))
              )}
            </div>

            <button className="new-chat-button" onClick={handleNewChat}>
              <span>+</span> Nova Conversa
            </button>
          </>
        )}
      </aside>

      <main className="main-content">
        <div className="chat-container" ref={chatContainerRef}>
          {messages.length === 0 ? (
            <div className="welcome-message">
              <div className="welcome-junimo">
                <Image
                  src="/images/junimo.png"
                  alt="Junimo"
                  width={64}
                  height={64}
                  className="junimo-icon"
                />
              </div>
              <h2>Bem-vindo ao Valley Bot!</h2>
              <p>Seu assistente para todas as dúvidas sobre Stardew Valley</p>
              
              <div className="welcome-suggestions">
                <p>Experimente perguntar:</p>
                <button 
                  className="suggestion-btn"
                  onClick={() => sendMessage("Como começar minha fazenda?")}
                >
                  Como começar minha fazenda?
                </button>
                <button 
                  className="suggestion-btn"
                  onClick={() => sendMessage("Quais são as melhores plantações?")}
                >
                  Quais são as melhores plantações?
                </button>
                <button 
                  className="suggestion-btn"
                  onClick={() => sendMessage("Como fazer amizade com os habitantes?")}
                >
                  Como fazer amizade com os habitantes?
                </button>
              </div>
            </div>
          ) : (
            messages.map((message, index) => (
              <div 
                key={index} 
                className={`message-box ${message.role === 'user' ? 'user-message' : 'assistant-message'}`}
              >
                {message.role === 'assistant' && (
                  <div className="assistant-header">
                    <Image
                      src="/images/junimo.png"
                      alt="Valley Assistant"
                      width={24}
                      height={24}
                    />
                    <div className="assistant-name">Valley Assistant</div>
                  </div>
                )}
                
                <div className="message-content">
                  {message.role === 'user' ? (
                    <p>{message.content}</p>
                  ) : (
                    <ReactMarkdown>{message.content}</ReactMarkdown>
                  )}
                </div>
                
                {message.timestamp && (
                  <div className="message-timestamp">
                    {typeof window !== 'undefined' ? message.timestamp.toLocaleTimeString([], { 
                      hour: '2-digit', 
                      minute: '2-digit',
                      hour12: false 
                    }) : ''}
                  </div>
                )}
              </div>
            ))
          )}
          
          {isLoading && (
            <div className="loading-indicator">
              <Image
                src="/images/junimo.png"
                alt="Carregando..."
                width={24}
                height={24}
                className="loading-junimo"
              />
              <p>Pensando...</p>
            </div>
          )}
        </div>

        <form onSubmit={handleSubmit} className="input-container">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyPress={handleKeyPress}
            placeholder="Digite sua mensagem..."
            className="chat-input"
            maxLength={500}
            disabled={isLoading}
          />
          <button 
            type="submit" 
            className="send-button" 
            disabled={!input.trim() || isLoading}
          >
            {isLoading ? 'Enviando...' : 'Enviar'}
          </button>
        </form>
      </main>
    </div>
  );
}
