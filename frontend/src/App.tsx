import { lazy, Suspense } from "react";
import { Toaster } from "@/components/ui/toaster";
import { Toaster as Sonner } from "@/components/ui/sonner";
import { TooltipProvider } from "@/components/ui/tooltip";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Routes, Route, Outlet, useMatch } from "react-router-dom";
import { SidebarProvider, SidebarTrigger, useSidebar } from "@/components/ui/sidebar";
import { AppSidebar } from "@/components/AppSidebar";
import { PageLoader } from "@/components/PageLoader";
import { AuthProvider } from "@/contexts/AuthContext";
import { ChatProvider } from "@/contexts/ChatContext";
import { ProtectedRoute } from "@/components/ProtectedRoute";
import { useChatHistory } from "@/hooks/useChat";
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

/** Título da conversa ativa pro header — cai pra "ValleyBot" fora de um chat. */
function HeaderTitle() {
  const match = useMatch("/chat/:chatId");
  const chatId = match?.params.chatId;
  const { data: chatHistory } = useChatHistory();
  const title = chatId ? chatHistory?.find((c) => c.id === chatId)?.title : undefined;

  return (
    <span className="truncate font-display text-sm font-medium text-foreground">
      {title ?? "ValleyBot"}
    </span>
  );
}

/**
 * Precisa ser um componente à parte (em vez de inline em AppLayout) porque
 * só dentro do <SidebarProvider> dá pra chamar useSidebar() — é de lá que
 * vem o setOpen(false) que fecha o sidebar quando o arraste passa do limite.
 */
function SidebarResizeHandle({
  wrapperRef,
  startResize,
}: {
  wrapperRef: React.RefObject<HTMLDivElement>;
  startResize: (e: React.MouseEvent, onCollapse: () => void) => void;
}) {
  const { setOpen } = useSidebar();
  return (
    <div
      role="separator"
      aria-orientation="vertical"
      aria-label="Redimensionar barra lateral"
      onMouseDown={(e) => startResize(e, () => setOpen(false))}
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
          <header className="h-12 flex items-center gap-2 border-b border-border/60 bg-background/80 px-3 backdrop-blur-sm">
            <SidebarTrigger />
            <HeaderTitle />
          </header>
          <main className="flex-1 flex flex-col">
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
