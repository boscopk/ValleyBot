import { lazy, Suspense, useState } from "react";
import { Toaster } from "@/components/ui/toaster";
import { Toaster as Sonner } from "@/components/ui/sonner";
import { TooltipProvider } from "@/components/ui/tooltip";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Routes, Route, Outlet, useMatch, useNavigate } from "react-router-dom";
import { SidebarProvider, SidebarTrigger, useSidebar } from "@/components/ui/sidebar";
import { Input } from "@/components/ui/input";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { ChevronDown, Pencil, Trash2 } from "lucide-react";
import { AppSidebar } from "@/components/AppSidebar";
import { PageLoader } from "@/components/PageLoader";
import { AuthProvider } from "@/contexts/AuthContext";
import { ChatProvider, useChat } from "@/contexts/ChatContext";
import { AuthDialogProvider } from "@/contexts/AuthDialogContext";
import { WhatsNewProvider } from "@/contexts/WhatsNewContext";
import { SignupNudge } from "@/components/SignupNudge";
import { ProtectedRoute } from "@/components/ProtectedRoute";
import { useChatHistory, useRenameChat, useDeleteChat } from "@/hooks/useChat";
import { useResizableSidebar } from "@/hooks/useResizableSidebar";

// Cada rota vira um chunk próprio, carregado só quando visitada.
const Index = lazy(() => import("./pages/Index"));
const Profile = lazy(() => import("./pages/Profile"));
const AdminFeedback = lazy(() => import("./pages/AdminFeedback"));
const AdminDashboard = lazy(() => import("./pages/AdminDashboard"));
const AdminMetrics = lazy(() => import("./pages/AdminMetrics"));
const Auth = lazy(() => import("./pages/Auth"));
const AuthCallback = lazy(() => import("./pages/AuthCallback"));
const ResetPassword = lazy(() => import("./pages/ResetPassword"));
const AuthConfirm = lazy(() => import("./pages/AuthConfirm"));
const NotFound = lazy(() => import("./pages/NotFound"));

const queryClient = new QueryClient({
  defaultOptions: {
    queries: { retry: 1, staleTime: 30_000, refetchOnWindowFocus: false },
  },
});

/**
 * Barra com o nome da conversa ativa. Duas coisas decidem se ela aparece:
 *
 * - Trigger da sidebar: só aqui quando a sidebar está FECHADA — aberta, o
 *   botão mora no próprio header da sidebar (igual Claude). Fechada, precisa
 *   de um jeito visível de reabrir (clicar na borda também funciona, mas não
 *   é descobrível sozinho).
 * - Título: aparece sempre que há uma conversa em andamento — isso inclui
 *   visitante (sem chat_id persistido, `messages` vem do ChatContext) e não
 *   só quando a conversa já tem entrada em `chatHistory` (que só existe
 *   logado). Sem isso, o header sumia assim que alguém sem login mandava a
 *   primeira mensagem, ou durante a janela entre criar um chat novo e o
 *   /chat/history revalidar — ficava tudo "uma coisa só" sem separação do
 *   topo, que era exatamente o que não devia acontecer.
 */
function AppHeader() {
  const navigate = useNavigate();
  const { open, isMobile } = useSidebar();
  const match = useMatch("/chat/:chatId");
  const chatId = match?.params.chatId;
  const { messages } = useChat();
  const { data: chatHistory } = useChatHistory();
  const chat = chatId ? chatHistory?.find((c) => c.id === chatId) : undefined;
  const renameChat = useRenameChat();
  const deleteChat = useDeleteChat();
  const [isEditing, setIsEditing] = useState(false);

  // No celular o sidebar é uma gaveta (estado `openMobile`, separado do `open`
  // do desktop, que fica true). Usar só `!open` escondia o botão no celular e
  // não havia outro jeito de abrir a gaveta.
  const showTrigger = isMobile || !open;
  const hasActiveConversation = !!chatId || messages.length > 0;

  if (!showTrigger && !hasActiveConversation) return null;

  const commitRename = (rawTitle: string) => {
    setIsEditing(false);
    if (!chat) return;
    const title = rawTitle.trim();
    if (!title || title === chat.title) return;
    renameChat.mutate({ id: chat.id, title });
  };

  return (
    <header className="h-12 flex items-center gap-2 border-b border-border/60 bg-background/80 px-3 backdrop-blur-sm">
      {showTrigger && <SidebarTrigger />}
      {hasActiveConversation &&
        (isEditing && chat ? (
          <Input
            autoFocus
            defaultValue={chat.title}
            onBlur={(e) => commitRename(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter") e.currentTarget.blur();
              if (e.key === "Escape") setIsEditing(false);
            }}
            onClick={(e) => e.stopPropagation()}
            className="h-7 max-w-xs text-sm"
          />
        ) : chat ? (
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <button
                type="button"
                className="flex min-w-0 max-w-xs items-center gap-1 rounded-md px-1.5 py-1 text-sm font-medium text-foreground hover:bg-accent/50"
              >
                <span className="truncate font-display">{chat.title}</span>
                <ChevronDown className="h-3.5 w-3.5 shrink-0 text-muted-foreground" />
              </button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="start">
              <DropdownMenuItem onClick={() => setIsEditing(true)}>
                <Pencil className="h-4 w-4 mr-2" />
                Renomear
              </DropdownMenuItem>
              <DropdownMenuItem
                onClick={() => deleteChat.mutate(chat.id, { onSuccess: () => navigate("/") })}
                className="text-destructive focus:text-destructive"
              >
                <Trash2 className="h-4 w-4 mr-2" />
                Excluir
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        ) : (
          // Conversa em andamento mas sem entrada em chatHistory ainda —
          // visitante (nunca vai ter) ou chat novo (aparece assim que o
          // invalidateQueries do ChatContext resolver).
          <span className="truncate px-1.5 font-display text-sm font-medium text-foreground">
            Conversa
          </span>
        ))}
    </header>
  );
}

/**
 * Precisa ser um componente à parte (em vez de inline em AppLayout) porque
 * só dentro do <SidebarProvider> dá pra chamar useSidebar() — é de lá que
 * vem o setOpen(false) que fecha o sidebar quando o arraste passa do limite.
 *
 * Com o sidebar fechado (offcanvas), o espaçador que normalmente reserva a
 * largura dele vira 0 — essa faixa acaba ficando encostada na borda esquerda
 * da tela sozinha, então um clique simples (sem arrastar) nela reabre o
 * sidebar, já que o botão de abrir mora só dentro dele agora.
 */
function SidebarResizeHandle({
  wrapperRef,
  startResize,
}: {
  wrapperRef: React.RefObject<HTMLDivElement>;
  startResize: (e: React.MouseEvent, onCollapse: () => void) => void;
}) {
  const { setOpen, toggleSidebar } = useSidebar();
  return (
    <div
      role="separator"
      aria-orientation="vertical"
      aria-label="Mostrar/redimensionar barra lateral"
      onMouseDown={(e) => startResize(e, () => setOpen(false))}
      onClick={toggleSidebar}
      className="hidden md:block w-1 shrink-0 cursor-col-resize bg-transparent transition-colors hover:bg-wood-ring/60 active:bg-wood-ring"
    />
  );
}

const AppLayout = () => {
  const { wrapperRef, width: sidebarWidth, startResize } = useResizableSidebar();

  return (
    <SidebarProvider
      ref={wrapperRef}
      style={{ "--sidebar-width": `${sidebarWidth}px` } as React.CSSProperties}
    >
      {/* h-screen (não min-h-screen!): precisa ser uma altura FIXA, não um
          mínimo, pra StardewChat's h-full (que depende de toda a cadeia de
          ancestrais ter altura definida) conseguir conter o scroll da lista
          de mensagens internamente. Com min-h-screen, uma resposta grande
          fazia a página INTEIRA crescer (empurrando o input pra fora da
          tela) em vez de só a lista de mensagens rolar por dentro. */}
      {/* AuthDialogProvider: login em popup por cima do chat (o sidebar e o
          convite pra criar conta abrem ele). ChatProvider envolve também o
          sidebar, que usa o startNewChat no "Nova Conversa". Os dois moram
          na rota de layout, que não remonta ao trocar de página (ver abaixo). */}
      <AuthDialogProvider>
        {/* Novidades: pop-up uma vez por anúncio + item no menu lateral */}
        <WhatsNewProvider>
        <ChatProvider>
          <SignupNudge />
          <div className="flex h-screen w-full">
            <AppSidebar />
            {/* Alça de redimensionar — fica bem na borda do sidebar (que é
                position:fixed por dentro do componente Sidebar; isto aqui é só o
                "espaçador" em fluxo normal logo depois dele). */}
            <SidebarResizeHandle wrapperRef={wrapperRef} startResize={startResize} />
            {/* min-w-0: sem isso o item flex não encolhe abaixo da largura do
                conteúdo, e o gráfico do Recharts (ResponsiveContainer mede o pai)
                alargava a página inteira com barra de rolagem horizontal. */}
            <div className="flex-1 flex flex-col min-h-0 min-w-0">
              {/* ChatProvider (lá em cima) fica acima do <Outlet> E do AppHeader
                  (que também lê `messages` dele pra saber se mostra o título), de
                  propósito: "/" e "/chat/:chatId" são <Route>s diferentes, então
                  o componente de página remonta ao navegar entre elas — qualquer
                  estado da conversa guardado nele se perderia. Aqui ele sobrevive
                  porque AppLayout não remonta (é a rota de layout). */}
              <AppHeader />
              {/* overflow-y-auto: páginas como Profile/Admin (altura de
                  conteúdo normal, sem scroll próprio) precisam de algum
                  ancestral que vire scrollável quando o conteúdo passa de
                  100vh-header — sem isso, min-h-0 só corta o excesso, sem
                  deixar alcançável. Pro chat isso nunca entra em ação: o
                  StardewChat já ocupa exatamente h-full com overflow-hidden
                  próprio e rolagem interna via ScrollArea. */}
              <main className="flex-1 flex flex-col min-h-0 overflow-y-auto">
                <Suspense fallback={<PageLoader />}>
                  <Outlet />
                </Suspense>
              </main>
            </div>
          </div>
        </ChatProvider>
        </WhatsNewProvider>
      </AuthDialogProvider>
    </SidebarProvider>
  );
};

const App = () => (
  <QueryClientProvider client={queryClient}>
    <TooltipProvider>
      <AuthProvider>
        <Toaster />
        <Sonner />
        <BrowserRouter>
          <Suspense fallback={<PageLoader />}>
            <Routes>
              <Route path="/auth" element={<Auth />} />
              <Route path="/auth/callback" element={<AuthCallback />} />
              <Route path="/auth/reset-password" element={<ResetPassword />} />
              <Route path="/auth/confirm" element={<AuthConfirm />} />
              <Route element={<AppLayout />}>
                {/* Chat é público: visitante também usa (sem salvar). */}
                <Route path="/" element={<Index />} />
                <Route path="/chat/:chatId" element={<Index />} />
                <Route
                  path="/profile"
                  element={
                    <ProtectedRoute>
                      <Profile />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/admin"
                  element={
                    <ProtectedRoute adminOnly>
                      <AdminDashboard />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/admin/metricas"
                  element={
                    <ProtectedRoute adminOnly>
                      <AdminMetrics />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/admin/feedback"
                  element={
                    <ProtectedRoute adminOnly>
                      <AdminFeedback />
                    </ProtectedRoute>
                  }
                />
                <Route path="*" element={<NotFound />} />
              </Route>
            </Routes>
          </Suspense>
        </BrowserRouter>
      </AuthProvider>
    </TooltipProvider>
  </QueryClientProvider>
);

export default App;
