import { useNavigate } from "react-router-dom";
import { useEffect } from "react";
import { Button } from "@/components/ui/button";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Separator } from "@/components/ui/separator";
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
} from "@/components/ui/sidebar";
import { 
  MessageSquarePlus, 
  MessageSquare, 
  User, 
  Trash2,
  Calendar,
  Clock,
  LogOut,
  Sparkles
} from "lucide-react";
import { useAuth } from "@/contexts/AuthContext";
import { useChat, useChatHistory } from "@/hooks/useChat";
import { toast } from "sonner";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";

export function AppSidebar() {
  const navigate = useNavigate();
  const { user, logout } = useAuth();
  const { startNewChat, loadChatMessages } = useChat();
  const { chatHistory, loadChatHistory, deleteChat } = useChatHistory();

  useEffect(() => {
    loadChatHistory();
  }, [loadChatHistory]);

  const handleNewChat = () => {
    startNewChat();
    navigate('/');
  };

  const handleChatSelect = async (chatId: string) => {
    await loadChatMessages(chatId);
    navigate('/');
  };

  const handleDeleteChat = async (chatId: string, e: React.MouseEvent) => {
    e.stopPropagation();
    await deleteChat(chatId);
  };

  const handleLogout = () => {
    logout();
    navigate('/auth');
  };

  return (
    <Sidebar>
      <SidebarHeader className="border-b border-border p-4">
        <div className="flex items-center gap-3">
          <div className="p-2 bg-gradient-farm rounded-lg shadow-soft">
            <Sparkles className="h-5 w-5 text-white" />
          </div>
          <div>
            <h1 className="text-lg font-semibold text-foreground">ValleyBot</h1>
            <p className="text-xs text-muted-foreground">Assistente Stardew Valley</p>
          </div>
        </div>
      </SidebarHeader>

      <SidebarContent className="flex flex-col h-full">
        {/* Nova Conversa */}
        <div className="p-4 border-b border-border">
          <Button 
            onClick={handleNewChat}
            className="w-full justify-start gap-2 bg-gradient-farm hover:shadow-glow transition-smooth"
          >
            <MessageSquarePlus className="h-4 w-4" />
            Nova Conversa
          </Button>
        </div>

        {/* Histórico de Conversas */}
        <div className="flex-1 overflow-hidden">
          <div className="px-4 py-2">
            <h3 className="text-sm font-medium text-muted-foreground">Histórico</h3>
          </div>
          <ScrollArea className="flex-1 px-2">
            <div className="space-y-1">
              {chatHistory.map((chat) => (
                <div key={chat.id} className="group relative">
                  <SidebarMenuButton
                    onClick={() => handleChatSelect(chat.id)}
                    className="w-full text-left p-3 rounded-lg hover:bg-muted/50 transition-colors cursor-pointer"
                  >
                    <div className="flex items-start gap-2">
                      <MessageSquare className="h-4 w-4 mt-1 text-muted-foreground flex-shrink-0" />
                      <div className="flex-1 min-w-0 space-y-1">
                        <p className="text-sm font-medium text-foreground truncate">
                          {chat.title}
                        </p>
                        {chat.last_message && (
                          <p className="text-xs text-muted-foreground truncate">
                            {chat.last_message}
                          </p>
                        )}
                        <div className="flex items-center gap-3 text-xs text-muted-foreground">
                          <div className="flex items-center gap-1">
                            <Calendar className="h-3 w-3" />
                            <span>
                              {new Date(chat.created_at).toLocaleDateString()}
                            </span>
                          </div>
                          <div className="flex items-center gap-1">
                            <Clock className="h-3 w-3" />
                            <span>
                              {new Date(chat.updated_at).toLocaleTimeString([], {
                                hour: '2-digit',
                                minute: '2-digit'
                              })}
                            </span>
                          </div>
                        </div>
                      </div>
                    </div>
                  </SidebarMenuButton>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={(e) => handleDeleteChat(chat.id, e)}
                    className="absolute right-2 top-2 opacity-0 group-hover:opacity-100 transition-opacity p-1 h-6 w-6 text-muted-foreground hover:text-destructive"
                  >
                    <Trash2 className="h-3 w-3" />
                  </Button>
                </div>
              ))}
              {chatHistory.length === 0 && (
                <div className="text-center py-8 text-muted-foreground">
                  <MessageSquare className="h-8 w-8 mx-auto mb-2 opacity-50" />
                  <p className="text-sm">Nenhuma conversa ainda</p>
                  <p className="text-xs">Comece uma nova conversa!</p>
                </div>
              )}
            </div>
          </ScrollArea>
        </div>
      </SidebarContent>

      <SidebarFooter>
        <Separator className="mb-2" />
        <SidebarMenu>
          <SidebarMenuItem>
            <SidebarMenuButton 
              onClick={() => navigate("/profile")}
              className="w-full justify-start p-3 gap-3"
            >
              <Avatar className="h-8 w-8">
                <AvatarImage src={user?.avatar_url} alt="Avatar do usuário" />
                <AvatarFallback className="bg-gradient-farm text-white text-sm">
                  {user?.username?.charAt(0).toUpperCase() || 'U'}
                </AvatarFallback>
              </Avatar>
              <div className="flex-1 text-left">
                <p className="text-sm font-medium">{user?.username || 'Usuário'}</p>
                <p className="text-xs text-muted-foreground">Ver perfil</p>
              </div>
            </SidebarMenuButton>
          </SidebarMenuItem>
          <SidebarMenuItem>
            <SidebarMenuButton 
              onClick={handleLogout}
              className="w-full justify-start text-destructive hover:text-destructive p-3"
            >
              <LogOut className="h-4 w-4" />
              <span>Sair</span>
            </SidebarMenuButton>
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarFooter>
    </Sidebar>
  );
}