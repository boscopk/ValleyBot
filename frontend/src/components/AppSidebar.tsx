import { useState } from "react";
import { NavLink, useLocation } from "react-router-dom";
import { MessageSquare, User, Plus, Clock, Sparkles } from "lucide-react";
import {
  Sidebar,
  SidebarContent,
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarHeader,
  SidebarFooter,
  useSidebar,
} from "@/components/ui/sidebar";
import { Button } from "@/components/ui/button";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { Separator } from "@/components/ui/separator";

const mockChatHistory = [
  { id: "1", title: "Dicas de cultivo de morangos", date: "Hoje", active: true },
  { id: "2", title: "Como pescar lendários", date: "Ontem", active: false },
  { id: "3", title: "Relacionamentos em Pelican Town", date: "2 dias", active: false },
  { id: "4", title: "Mineração eficiente", date: "3 dias", active: false },
  { id: "5", title: "Estratégias de lucro", date: "1 semana", active: false },
  { id: "6", title: "Eventos sazonais", date: "1 semana", active: false },
  { id: "7", title: "Receitas e cozinha", date: "2 semanas", active: false },
  { id: "8", title: "Bundle do centro comunitário", date: "2 semanas", active: false },
];

export function AppSidebar() {
  const { state } = useSidebar();
  const location = useLocation();
  const currentPath = location.pathname;

  const isActive = (path: string) => currentPath === path;
  const getNavCls = ({ isActive }: { isActive: boolean }) =>
    isActive ? "bg-sidebar-accent text-sidebar-accent-foreground font-medium" : "hover:bg-sidebar-accent/50";

  return (
    <Sidebar
      collapsible="icon"
    >
      <SidebarHeader className="p-4">
        <div className="flex items-center gap-2 group-data-[collapsible=icon]:justify-center">
          <div className="p-1.5 bg-gradient-farm rounded-lg shadow-soft">
            <Sparkles className="h-5 w-5 text-white" />
          </div>
          <h2 className="font-semibold text-sidebar-foreground group-data-[collapsible=icon]:hidden">
            Stardew Assistant
          </h2>
        </div>
      </SidebarHeader>

      <SidebarContent>
        {/* Nova Conversa */}
        <div className="p-2">
          <Button 
            variant="outline" 
            className="w-full justify-start gap-2 bg-sidebar-background border-sidebar-border hover:bg-sidebar-accent group-data-[collapsible=icon]:justify-center group-data-[collapsible=icon]:px-2"
          >
            <Plus className="h-4 w-4" />
            <span className="group-data-[collapsible=icon]:hidden">Nova conversa</span>
          </Button>
        </div>

        <Separator className="mx-2" />

        {/* Histórico */}
        <SidebarGroup>
          <SidebarGroupLabel className="text-xs text-sidebar-foreground/60 px-2 group-data-[collapsible=icon]:hidden">
            Histórico
          </SidebarGroupLabel>
          <SidebarGroupContent>
            <SidebarMenu>
              {mockChatHistory.map((chat) => (
                <SidebarMenuItem key={chat.id}>
                  <SidebarMenuButton 
                    asChild
                    className={`${chat.active ? 'bg-sidebar-accent text-sidebar-accent-foreground' : ''} hover:bg-sidebar-accent/50`}
                  >
                    <NavLink to="/" className="flex items-center gap-2">
                      <MessageSquare className="h-4 w-4 flex-shrink-0" />
                      <div className="flex-1 min-w-0 group-data-[collapsible=icon]:hidden">
                        <p className="text-sm truncate">{chat.title}</p>
                        <p className="text-xs text-sidebar-foreground/60">{chat.date}</p>
                      </div>
                    </NavLink>
                  </SidebarMenuButton>
                </SidebarMenuItem>
              ))}
            </SidebarMenu>
          </SidebarGroupContent>
        </SidebarGroup>
      </SidebarContent>

      <SidebarFooter className="p-2">
        <Separator className="mb-2" />
        <SidebarMenu>
          <SidebarMenuItem>
            <SidebarMenuButton asChild className={getNavCls({ isActive: isActive('/profile') })}>
              <NavLink to="/profile" className="flex items-center gap-3 p-2">
                <Avatar className="h-8 w-8">
                  <AvatarImage src="" alt="Fazendeiro" />
                  <AvatarFallback className="bg-gradient-farm text-white text-sm">F</AvatarFallback>
                </Avatar>
                <div className="flex-1 min-w-0 group-data-[collapsible=icon]:hidden">
                  <p className="text-sm font-medium truncate">Fazendeiro</p>
                  <p className="text-xs text-sidebar-foreground/60">Ver perfil</p>
                </div>
              </NavLink>
            </SidebarMenuButton>
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarFooter>
    </Sidebar>
  );
}