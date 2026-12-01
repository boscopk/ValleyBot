import { lazy, Suspense, useState } from "react";
import { Toaster } from "@/components/ui/toaster";
import { Toaster as Sonner } from "@/components/ui/sonner";
import { TooltipProvider } from "@/components/ui/tooltip";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Routes, Route, Outlet, useMatch, useNavigate } from "react-router-dom";
import { SidebarProvider, useSidebar } from "@/components/ui/sidebar";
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
import { ChatProvider } from "@/contexts/ChatContext";
import { ProtectedRoute } from "@/components/ProtectedRoute";
import { useChatHistory, useRenameChat, useDeleteChat } from "@/hooks/useChat";
import { useResizableSidebar } from "@/hooks/useResizableSidebar";

// Cada rota vira um chunk próprio, carregado só quando visitada.
const Index = lazy(() => import("./pages/Index"));
const Profile = lazy(() => import("./pages/Profile"));
const AdminFeedback = lazy(() => import("./pages/AdminFeedback"));
const AdminDashboard = lazy(() => import("./pages/AdminDashboard"));
const Auth = lazy(() => import("./pages/Auth"));
const AuthCallback = lazy(() => import("./pages/AuthCallback"));
const ResetPassword = lazy(() => import("./pages/ResetPassword"));
const NotFound = lazy(() => import("./pages/NotFound"));

const queryClient = new QueryClient({
  defaultOptions: {
    queries: { retry: 1, staleTime: 30_000, refetchOnWindowFocus: false },
  },
});

/**
 * Barra com o nome da conversa ativa — some por completo fora de um chat (o
 * botão de abrir/fechar a sidebar mora na própria sidebar agora, igual ao
 * Claude, então essa barra não precisa existir só pra carregar esse botão).
 */
function AppHeader() {
  const navigate = useNavigate();
  const match = useMatch("/chat/:chatId");
  const chatId = match?.params.chatId;
  const { data: chatHistory } = useChatHistory();
  const chat = chatId ? chatHistory?.find((c) => c.id === chatId) : undefined;
  const renameChat = useRenameChat();
  const deleteChat = useDeleteChat();
  const [isEditing, setIsEditing] = useState(false);

  if (!chat) return null;

  const commitRename = (rawTitle: string) => {
    setIsEditing(false);
    const title = rawTitle.trim();
    if (!title || title === chat.title) return;
    renameChat.mutate({ id: chat.id, title });
  };

  return (
    <header className="h-12 flex items-center gap-2 border-b border-border/60 bg-background/80 px-3 backdrop-blur-sm">
      {isEditing ? (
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
      ) : (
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
      )}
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
      <div className="flex min-h-screen w-full">
        <AppSidebar />
        {/* Alça de redimensionar — fica bem na borda do sidebar (que é
            position:fixed por dentro do componente Sidebar; isto aqui é só o
            "espaçador" em fluxo normal logo depois dele). */}
        <SidebarResizeHandle wrapperRef={wrapperRef} startResize={startResize} />
        <div className="flex-1 flex flex-col">
          <AppHeader />
          <main className="flex-1 flex flex-col min-h-0">
            {/* ChatProvider mora aqui, acima do <Outlet>, de propósito: "/" e
                "/chat/:chatId" são <Route>s diferentes, então o componente de
                página remonta ao navegar entre elas — qualquer estado da
                conversa guardado nele se perderia. Aqui ele sobrevive porque
                AppLayout não remonta (é a rota de layout). */}
            <ChatProvider>
              <Suspense fallback={<PageLoader />}>
                <Outlet />
              </Suspense>
            </ChatProvider>
          </main>
        </div>
      </div>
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
