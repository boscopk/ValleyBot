import { useState } from "react";
import { useNavigate, useMatch } from "react-router-dom";
import { formatDistanceToNow } from "date-fns";
import { ptBR } from "date-fns/locale";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Separator } from "@/components/ui/separator";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarTrigger,
  useSidebar,
} from "@/components/ui/sidebar";
import {
  MessageSquarePlus,
  MessageSquare,
  MoreVertical,
  Pencil,
  Trash2,
  LogOut,
  LogIn,
  ShieldCheck,
  HeartHandshake,
  MessageSquareHeart,
  Sparkles,
} from "lucide-react";
import { useAuth } from "@/contexts/AuthContext";
import { useAuthDialog } from "@/contexts/AuthDialogContext";
import { useChat } from "@/contexts/ChatContext";
import { useWhatsNew } from "@/contexts/WhatsNewContext";
import { DonationDialog } from "@/components/DonationDialog";
import { FeedbackDialog } from "@/components/FeedbackDialog";
import { useChatHistory, useDeleteChat, useRenameChat } from "@/hooks/useChat";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { cn } from "@/lib/utils";
import junimo from "@/assets/junimo.png";
import { junimoForChat } from "@/lib/junimoVariants";

export function AppSidebar() {
  const routerNavigate = useNavigate();
  const { setOpenMobile } = useSidebar();
  // No celular o sidebar é uma gaveta por cima da tela: fecha ao navegar, senão
  // ela continua cobrindo a conversa que a pessoa acabou de escolher.
  const navigate = (to: string) => {
    routerNavigate(to);
    setOpenMobile(false);
  };
  const { user, signOut, isAuthenticated } = useAuth();
  const { openAuth } = useAuthDialog();
  const { startNewChat } = useChat();
  const { unseen: newsUnseen, openWhatsNew } = useWhatsNew();
  // Popup por cima do chat (a conversa do visitante continua na tela).
  const openLogin = (tab: "login" | "register" = "login") => {
    setOpenMobile(false);
    openAuth({ tab });
  };
  const activeMatch = useMatch("/chat/:chatId");
  const activeChatId = activeMatch?.params.chatId ?? null;

  const { data: chatHistory = [], isLoading } = useChatHistory();
  const deleteChat = useDeleteChat();
  const renameChat = useRenameChat();
  const [editingId, setEditingId] = useState<string | null>(null);

  const handleDelete = (id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    deleteChat.mutate(id, {
      onSuccess: () => {
        if (activeChatId === id) navigate("/");
      },
    });
  };

  const commitRename = (id: string, rawTitle: string, originalTitle: string) => {
    setEditingId(null);
    const title = rawTitle.trim();
    if (!title || title === originalTitle) return;
    renameChat.mutate({ id, title });
  };

  const handleLogout = async () => {
    await signOut();
    navigate("/");
  };

  return (
    <Sidebar>
      <SidebarHeader className="border-b border-sidebar-border p-3">
        <div className="flex items-center gap-2">
          {/* Fica na própria sidebar (como no Claude) em vez de preso na
              barra de conteúdo — essa aqui some quando não há conversa
              ativa, então o botão de esconder/mostrar não pode morar lá. */}
          <SidebarTrigger className="shrink-0 text-sidebar-foreground hover:bg-sidebar-accent hover:text-sidebar-accent-foreground" />
          {/* Logo leva pra tela inicial (padrão da web). Só navega — não usa o
              startNewChat, que apagaria a conversa do visitante; pra começar
              do zero tem o "Nova Conversa". */}
          <button
            type="button"
            onClick={() => navigate("/")}
            aria-label="ValleyBot — ir para a tela inicial"
            className="flex flex-1 items-center gap-3 rounded-2xl panel-wood p-3 text-left transition-smooth hover:brightness-110 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50"
          >
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-card/90">
              <img src={junimo} alt="" className="h-7 w-7 object-contain" />
            </div>
            <div>
              <h1 className="font-display text-base font-semibold text-wood-ink">ValleyBot</h1>
              <p className="text-xs text-wood-ink/70">Assistente Stardew Valley</p>
            </div>
          </button>
        </div>
      </SidebarHeader>

      <SidebarContent className="flex flex-col h-full">
        {/* Nova Conversa */}
        <div className="p-3">
          <Button
            onClick={() => {
              startNewChat();
              setOpenMobile(false);
            }}
            className="w-full justify-start gap-2 rounded-xl panel-wood text-wood-ink hover:brightness-110 transition-smooth"
          >
            <MessageSquarePlus className="h-4 w-4" />
            Nova Conversa
          </Button>
        </div>

        {isAuthenticated ? (
          <div className="flex min-h-0 flex-1 flex-col overflow-hidden">
            <div className="px-4 py-2">
              <h3 className="text-sm font-medium text-sidebar-foreground/60">Histórico</h3>
            </div>
            <ScrollArea className="min-h-0 flex-1 px-2">
              <div className="space-y-1">
                {chatHistory.map((chat) => (
                  <div key={chat.id} className="group relative">
                    {editingId === chat.id ? (
                      <Input
                        autoFocus
                        defaultValue={chat.title}
                        onBlur={(e) => commitRename(chat.id, e.target.value, chat.title)}
                        onKeyDown={(e) => {
                          if (e.key === "Enter") e.currentTarget.blur();
                          if (e.key === "Escape") setEditingId(null);
                        }}
                        onClick={(e) => e.stopPropagation()}
                        className="h-auto rounded-xl border-sidebar-ring bg-sidebar-accent px-2.5 py-2 text-sm text-sidebar-foreground"
                      />
                    ) : (
                      <Tooltip>
                        <TooltipTrigger asChild>
                          <div
                            className={cn(
                              "flex w-full items-center gap-1 rounded-xl text-sidebar-foreground transition-colors hover:bg-sidebar-accent",
                              activeChatId === chat.id && "bg-sidebar-accent",
                            )}
                          >
                            {/* SidebarMenuButton já vem com w-full fixo nas
                                classes dele — "flex-1" nele mesmo entra em
                                conflito com esse w-full (ambos ficam no
                                className final, e o w-full vence, empurrando
                                o botão de "..." pra fora da tela). Por isso o
                                flex-1 vai num div por fora, não no botão. */}
                            <div className="min-w-0 flex-1">
                              <SidebarMenuButton
                                onClick={() => navigate(`/chat/${chat.id}`)}
                                className="w-full justify-start gap-2 p-2.5 text-left hover:bg-transparent"
                              >
                                <img
                                  src={junimoForChat(chat.id)}
                                  alt=""
                                  className="h-5 w-5 shrink-0 object-contain"
                                />
                                <p className="min-w-0 flex-1 truncate text-sm">
                                  {chat.title}
                                </p>
                              </SidebarMenuButton>
                            </div>

                            {/* Botão sempre em fluxo normal (nunca absolute)
                                — não some durante resize nem depende de hover. */}
                            <DropdownMenu>
                              <DropdownMenuTrigger asChild>
                                <Button
                                  variant="ghost"
                                  size="sm"
                                  onClick={(e) => e.stopPropagation()}
                                  className="h-7 w-7 shrink-0 p-1 mr-1.5 text-sidebar-foreground/70 hover:bg-sidebar-ring/30 hover:text-sidebar-foreground"
                                >
                                  <MoreVertical className="h-3.5 w-3.5" />
                                </Button>
                              </DropdownMenuTrigger>
                              <DropdownMenuContent align="end">
                                <DropdownMenuItem onClick={() => setEditingId(chat.id)}>
                                  <Pencil className="h-4 w-4 mr-2" />
                                  Renomear
                                </DropdownMenuItem>
                                <DropdownMenuItem
                                  onClick={(e) => handleDelete(chat.id, e)}
                                  className="text-destructive focus:text-destructive"
                                >
                                  <Trash2 className="h-4 w-4 mr-2" />
                                  Excluir
                                </DropdownMenuItem>
                              </DropdownMenuContent>
                            </DropdownMenu>
                          </div>
                        </TooltipTrigger>
                        <TooltipContent
                          side="right"
                          align="start"
                          sideOffset={10}
                          className="max-w-[260px] space-y-0.5 border-wood-frame bg-wood text-wood-ink"
                        >
                          <p className="text-sm font-medium leading-snug">{chat.title}</p>
                          <p className="text-xs text-wood-ink/70">
                            {formatDistanceToNow(new Date(chat.updated_at), {
                              addSuffix: true,
                              locale: ptBR,
                            })}
                          </p>
                        </TooltipContent>
                      </Tooltip>
                    )}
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
          // Onde ficaria o histórico: mostra o que a pessoa ganha entrando.
          <div className="flex-1 overflow-hidden">
            <div className="px-4 py-2">
              <h3 className="text-sm font-medium text-sidebar-foreground/60">Histórico</h3>
            </div>
            <div className="px-3">
              <div className="space-y-1.5 opacity-40" aria-hidden="true">
                {["w-4/5", "w-3/5", "w-2/3"].map((w) => (
                  <div key={w} className="flex items-center gap-2 rounded-xl p-2.5">
                    <div className="h-5 w-5 shrink-0 rounded-md bg-sidebar-foreground/20" />
                    <div className={cn("h-2.5 rounded-full bg-sidebar-foreground/20", w)} />
                  </div>
                ))}
              </div>
              <div className="mt-3 space-y-3 rounded-xl border border-dashed border-sidebar-border p-4 text-center">
                <p className="text-sm text-sidebar-foreground/80">
                  Suas conversas ficam salvas aqui. Entre pra não perder.
                </p>
                <Button
                  size="sm"
                  onClick={() => openLogin("register")}
                  className="w-full gap-2 bg-gradient-farm text-white hover:brightness-110"
                >
                  <LogIn className="h-4 w-4" />
                  Criar conta grátis
                </Button>
                <button
                  type="button"
                  onClick={() => openLogin("login")}
                  className="text-xs text-sidebar-foreground/70 hover:text-sidebar-foreground hover:underline"
                >
                  Já tenho conta
                </button>
              </div>
            </div>
          </div>
        )}
      </SidebarContent>

      <SidebarFooter className="p-2">
        <Separator className="mb-2 bg-sidebar-border" />
        <SidebarMenu>
          <SidebarMenuItem>
            <SidebarMenuButton
              onClick={() => {
                setOpenMobile(false);
                openWhatsNew();
              }}
              className="w-full justify-start p-3 gap-3 text-sidebar-foreground hover:bg-sidebar-accent hover:text-sidebar-accent-foreground"
            >
              <Sparkles className="h-4 w-4" />
              <span>Novidades</span>
              {newsUnseen && (
                <span className="ml-auto h-2 w-2 rounded-full bg-berry" aria-label="novidade não vista" />
              )}
            </SidebarMenuButton>
          </SidebarMenuItem>
          <SidebarMenuItem>
            <FeedbackDialog
              trigger={
                <SidebarMenuButton className="w-full justify-start p-3 gap-3 text-sidebar-foreground hover:bg-sidebar-accent hover:text-sidebar-accent-foreground">
                  <MessageSquareHeart className="h-4 w-4" />
                  <span>Enviar feedback</span>
                </SidebarMenuButton>
              }
            />
          </SidebarMenuItem>
          <SidebarMenuItem>
            <DonationDialog
              trigger={
                <SidebarMenuButton className="w-full justify-start p-3 gap-3 text-sidebar-foreground hover:bg-sidebar-accent hover:text-sidebar-accent-foreground">
                  <HeartHandshake className="h-4 w-4" />
                  <span>Apoiar o projeto</span>
                </SidebarMenuButton>
              }
            />
          </SidebarMenuItem>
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
              {user?.is_admin && (
                <SidebarMenuItem>
                  <SidebarMenuButton
                    onClick={() => navigate("/admin")}
                    className="w-full justify-start p-3 gap-3 text-sidebar-foreground hover:bg-sidebar-accent hover:text-sidebar-accent-foreground"
                  >
                    <ShieldCheck className="h-4 w-4" />
                    <span>Painel admin</span>
                  </SidebarMenuButton>
                </SidebarMenuItem>
              )}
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
                onClick={() => openLogin("login")}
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
