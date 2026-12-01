import { useNavigate, useMatch } from "react-router-dom";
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
  Trash2,
  LogOut,
  LogIn,
} from "lucide-react";
import { useAuth } from "@/contexts/AuthContext";
import { useChatHistory, useDeleteChat } from "@/hooks/useChat";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { cn } from "@/lib/utils";
import junimo from "@/assets/junimo.png";
import { junimoForChat } from "@/lib/junimoVariants";

export function AppSidebar() {
  const navigate = useNavigate();
  const { user, signOut, isAuthenticated } = useAuth();
  const activeMatch = useMatch("/chat/:chatId");
  const activeChatId = activeMatch?.params.chatId ?? null;

  const { data: chatHistory = [], isLoading } = useChatHistory();
  const deleteChat = useDeleteChat();

  const handleDelete = (id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    deleteChat.mutate(id, {
      onSuccess: () => {
        if (activeChatId === id) navigate("/");
      },
    });
  };

  const handleLogout = async () => {
    await signOut();
    navigate("/auth");
  };

  return (
    <Sidebar>
      <SidebarHeader className="border-b border-sidebar-border p-3">
        <div className="flex items-center gap-3 rounded-2xl bg-card/95 p-3 shadow-soft">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-primary/10">
            <img src={junimo} alt="" className="h-7 w-7 object-contain" />
          </div>
          <div>
            <h1 className="font-display text-base font-semibold text-foreground">ValleyBot</h1>
            <p className="text-xs text-muted-foreground">Assistente Stardew Valley</p>
          </div>
        </div>
      </SidebarHeader>

      <SidebarContent className="flex flex-col h-full">
        {/* Nova Conversa */}
        <div className="p-3">
          <Button
            onClick={() => navigate("/")}
            className="w-full justify-start gap-2 bg-gradient-harvest text-accent-foreground hover:shadow-glow transition-smooth"
          >
            <MessageSquarePlus className="h-4 w-4" />
            Nova Conversa
          </Button>
        </div>

        {isAuthenticated ? (
          <div className="flex-1 overflow-hidden">
            <div className="px-4 py-2">
              <h3 className="text-sm font-medium text-sidebar-foreground/60">Histórico</h3>
            </div>
            <ScrollArea className="flex-1 px-2">
              <div className="space-y-1">
                {chatHistory.map((chat) => (
                  <div key={chat.id} className="group relative">
                    <SidebarMenuButton
                      onClick={() => navigate(`/chat/${chat.id}`)}
                      className={cn(
                        "w-full text-left p-2.5 pr-8 rounded-xl hover:bg-sidebar-accent transition-colors cursor-pointer text-sidebar-foreground",
                        activeChatId === chat.id && "bg-sidebar-accent",
                      )}
                      title={chat.title}
                    >
                      <div className="flex items-center gap-2 min-w-0">
                        <img
                          src={junimoForChat(chat.id)}
                          alt=""
                          className="h-5 w-5 object-contain flex-shrink-0"
                        />
                        <p className="flex-1 min-w-0 truncate text-sm">
                          {chat.title}
                        </p>
                      </div>
                    </SidebarMenuButton>
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={(e) => handleDelete(chat.id, e)}
                      className="absolute right-1.5 top-1/2 -translate-y-1/2 opacity-0 group-hover:opacity-100 transition-opacity p-1 h-6 w-6 text-sidebar-foreground/50 hover:bg-transparent hover:text-destructive"
                    >
                      <Trash2 className="h-3 w-3" />
                    </Button>
                  </div>
                ))}

                {!isLoading && chatHistory.length === 0 && (
                  <div className="text-center py-8 text-sidebar-foreground/50">
                    <MessageSquare className="h-8 w-8 mx-auto mb-2 opacity-50" />
                    <p className="text-sm">Nenhuma conversa ainda</p>
                    <p className="text-xs">Comece uma nova conversa!</p>
                  </div>
                )}
              </div>
            </ScrollArea>
          </div>
        ) : (
          <div className="flex-1 flex flex-col items-center justify-center gap-3 p-6 text-center text-sidebar-foreground/60">
            <MessageSquare className="h-8 w-8 opacity-50" />
            <p className="text-sm">
              Entre para salvar suas conversas e ver o histórico.
            </p>
            <Button
              variant="outline"
              size="sm"
              onClick={() => navigate("/auth")}
              className="gap-2 border-sidebar-border text-sidebar-foreground hover:bg-sidebar-accent hover:text-sidebar-accent-foreground"
            >
              <LogIn className="h-4 w-4" />
              Entrar
            </Button>
          </div>
        )}
      </SidebarContent>

      <SidebarFooter className="p-2">
        <Separator className="mb-2 bg-sidebar-border" />
        <SidebarMenu>
          {isAuthenticated ? (
            <>
              <SidebarMenuItem>
                <SidebarMenuButton
                  onClick={() => navigate("/profile")}
                  className="w-full justify-start p-3 gap-3 text-sidebar-foreground hover:bg-sidebar-accent hover:text-sidebar-accent-foreground"
                >
                  <Avatar className="h-8 w-8">
                    <AvatarImage src={user?.avatar_url ?? undefined} alt="Avatar" />
                    <AvatarFallback className="bg-gradient-farm text-white text-sm">
                      {user?.username?.charAt(0).toUpperCase() ?? "U"}
                    </AvatarFallback>
                  </Avatar>
                  <div className="flex-1 text-left">
                    <p className="text-sm font-medium">{user?.username ?? "Usuário"}</p>
                    <p className="text-xs text-sidebar-foreground/60">Ver perfil</p>
                  </div>
                </SidebarMenuButton>
              </SidebarMenuItem>
              <SidebarMenuItem>
                <SidebarMenuButton
                  onClick={handleLogout}
                  className="w-full justify-start text-destructive hover:text-destructive hover:bg-sidebar-accent p-3"
                >
                  <LogOut className="h-4 w-4" />
                  <span>Sair</span>
                </SidebarMenuButton>
              </SidebarMenuItem>
            </>
          ) : (
            <SidebarMenuItem>
              <SidebarMenuButton
                onClick={() => navigate("/auth")}
                className="w-full justify-start p-3 gap-3 text-sidebar-foreground hover:bg-sidebar-accent hover:text-sidebar-accent-foreground"
              >
                <LogIn className="h-4 w-4" />
                <span>Entrar / Criar conta</span>
              </SidebarMenuButton>
            </SidebarMenuItem>
          )}
        </SidebarMenu>
      </SidebarFooter>
    </Sidebar>
  );
}
