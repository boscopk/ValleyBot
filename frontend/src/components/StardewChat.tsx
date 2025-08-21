import { useState, useEffect, useRef } from "react";
import { ChatMessage } from "./ChatMessage";
import { ChatInput } from "./ChatInput";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Card } from "@/components/ui/card";
import { Sparkles } from "lucide-react";
import farmBackground from "@/assets/farm-background.jpg";

interface Message {
  id: string;
  text: string;
  isUser: boolean;
  timestamp: Date;
}

export function StardewChat() {
  const [messages, setMessages] = useState<Message[]>([
    {
      id: "welcome",
      text: "Olá, fazendeiro! 🌾 Sou seu assistente especializado em Stardew Valley. Posso te ajudar com dicas sobre cultivo, relacionamentos, mineração, pesca e muito mais! O que você gostaria de saber sobre o vale?",
      isUser: false,
      timestamp: new Date(),
    },
  ]);
  
  const [isLoading, setIsLoading] = useState(false);
  const scrollAreaRef = useRef<HTMLDivElement>(null);

  const scrollToBottom = () => {
    if (scrollAreaRef.current) {
      const scrollContainer = scrollAreaRef.current.querySelector('[data-radix-scroll-area-viewport]');
      if (scrollContainer) {
        scrollContainer.scrollTop = scrollContainer.scrollHeight;
      }
    }
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const simulateBotResponse = (userMessage: string): string => {
    const lowerMessage = userMessage.toLowerCase();
    
    if (lowerMessage.includes("cultivo") || lowerMessage.includes("plantar") || lowerMessage.includes("colheita")) {
      return "🌱 Para ter sucesso no cultivo, lembre-se:\n• Regue suas plantas diariamente\n• Use fertilizantes para melhor qualidade\n• Plante cultivos de acordo com a estação\n• Cerejas são ótimas para o verão!\n\nQue cultivo específico te interessa?";
    }
    
    if (lowerMessage.includes("pesca") || lowerMessage.includes("pescar") || lowerMessage.includes("peixe")) {
      return "🎣 Dicas de pesca:\n• Cada local tem peixes específicos\n• Diferentes estações = peixes diferentes\n• Use iscas para atrair peixes raros\n• O tempo e clima afetam quais peixes aparecem\n\nOnde você está tentando pescar?";
    }
    
    if (lowerMessage.includes("mineração") || lowerMessage.includes("mina") || lowerMessage.includes("minério")) {
      return "⛏️ Sobre mineração:\n• Leve comida para recuperar energia\n• Escadas te ajudam a descer mais rápido\n• Alguns andares têm recursos específicos\n• Cuidado com os monstros nos andares mais profundos!\n\nQual andar você está explorando?";
    }
    
    if (lowerMessage.includes("relacionamento") || lowerMessage.includes("casamento") || lowerMessage.includes("namorar")) {
      return "💕 Para melhorar relacionamentos:\n• Dê presentes que a pessoa gosta (2x por semana)\n• Converse diariamente\n• Complete missões quando disponíveis\n• Participe de eventos especiais\n\nCom quem você quer melhorar o relacionamento?";
    }
    
    if (lowerMessage.includes("dinheiro") || lowerMessage.includes("lucro") || lowerMessage.includes("ganhar")) {
      return "💰 Para ganhar dinheiro:\n• Cultive morangos na primavera\n• Mirtilos no verão são muito lucrativos\n• Processe seus produtos (maionese, queijo, vinho)\n• Mineração pode render muito dinheiro\n• Pesca também é uma boa fonte de renda\n\nQual método te interessa mais?";
    }

    return "🤔 Interessante pergunta! Embora eu tenha muito conhecimento sobre Stardew Valley, essa pergunta específica precisa de mais contexto. Você pode me dar mais detalhes ou perguntar sobre:\n• Cultivo e agricultura\n• Pesca\n• Mineração\n• Relacionamentos\n• Estratégias de dinheiro\n• Eventos do jogo";
  };

  const handleSendMessage = async (text: string) => {
    const userMessage: Message = {
      id: Date.now().toString(),
      text,
      isUser: true,
      timestamp: new Date(),
    };

    setMessages(prev => [...prev, userMessage]);
    setIsLoading(true);

    // Simulate thinking time
    await new Promise(resolve => setTimeout(resolve, 1000 + Math.random() * 2000));

    const botResponse: Message = {
      id: (Date.now() + 1).toString(),
      text: simulateBotResponse(text),
      isUser: false,
      timestamp: new Date(),
    };

    setMessages(prev => [...prev, botResponse]);
    setIsLoading(false);
  };

  return (
    <div className="flex flex-col h-screen bg-gradient-sky relative overflow-hidden">
      {/* Background Image */}
      <div 
        className="absolute inset-0 opacity-10 bg-cover bg-center bg-no-repeat"
        style={{ backgroundImage: `url(${farmBackground})` }}
      />
      
      {/* Header */}
      <header className="relative z-10 border-b border-border/50 bg-card/80 backdrop-blur-sm">
        <div className="container mx-auto px-4 py-4">
          <div className="flex items-center gap-3">
            <div className="p-2 bg-gradient-farm rounded-lg shadow-soft">
              <Sparkles className="h-6 w-6 text-white" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-foreground">Assistente Stardew Valley</h1>
              <p className="text-sm text-muted-foreground">Seu guia especializado para a fazenda</p>
            </div>
          </div>
        </div>
      </header>

      {/* Chat Area */}
      <div className="flex-1 relative z-10">
        <ScrollArea className="h-full" ref={scrollAreaRef}>
          <div className="container mx-auto px-4 py-6 max-w-4xl">
            {messages.map((message) => (
              <ChatMessage
                key={message.id}
                message={message.text}
                isUser={message.isUser}
                timestamp={message.timestamp}
              />
            ))}
            
            {isLoading && (
              <div className="flex gap-3 mb-6">
                <div className="flex-shrink-0 w-8 h-8 rounded-full bg-chat-bot text-chat-bot-foreground flex items-center justify-center shadow-soft">
                  <Sparkles className="h-4 w-4 animate-pulse" />
                </div>
                <div className="bg-chat-bot text-chat-bot-foreground rounded-lg rounded-bl-sm px-4 py-3 shadow-soft">
                  <div className="flex gap-1">
                    <div className="w-2 h-2 bg-current rounded-full animate-pulse"></div>
                    <div className="w-2 h-2 bg-current rounded-full animate-pulse" style={{ animationDelay: '0.2s' }}></div>
                    <div className="w-2 h-2 bg-current rounded-full animate-pulse" style={{ animationDelay: '0.4s' }}></div>
                  </div>
                </div>
              </div>
            )}
          </div>
        </ScrollArea>
      </div>

      {/* Input Area */}
      <div className="relative z-10 bg-card/90 backdrop-blur-sm border-t border-border/50">
        <div className="container mx-auto max-w-4xl">
          <ChatInput onSendMessage={handleSendMessage} isLoading={isLoading} />
        </div>
      </div>
    </div>
  );
}