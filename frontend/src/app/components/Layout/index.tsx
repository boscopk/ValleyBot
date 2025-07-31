'use client';

import { ReactNode } from 'react';
import { usePathname } from 'next/navigation';
import { useAuth } from '@/app/context/AuthContext';
import Header from './Header';
import Sidebar from './Sidebar';
import styles from './Layout.module.css';

interface LayoutProps {
  children: ReactNode;
  chats?: {
    id: string;
    title: string;
    last_message?: string;
    created_at: string;
  }[];
  currentChatId?: string;
  onNewChat?: () => void;
  onChatSelect?: (chatId: string) => void;
  onChatRename?: (chatId: string, newTitle: string) => void;
  onChatDelete?: (chatId: string) => void;
}

export default function Layout({
  children,
  chats = [],
  currentChatId,
  onNewChat = () => {},
  onChatSelect = () => {},
  onChatRename = () => {},
  onChatDelete = () => {},
}: LayoutProps) {
  const { user } = useAuth();
  const pathname = usePathname();
  
  // Páginas que não devem mostrar o sidebar
  const noSidebarPages = ['/login', '/register', '/support'];
  const showSidebar = user && !noSidebarPages.includes(pathname);

  return (
    <div className={styles.layout}>
      <Header />
      <div className={styles.main}>
        {showSidebar && (
          <Sidebar
            chats={chats}
            currentChatId={currentChatId}
            onNewChat={onNewChat}
            onChatSelect={onChatSelect}
            onChatRename={onChatRename}
            onChatDelete={onChatDelete}
          />
        )}
        <main className={styles.content}>{children}</main>
      </div>
    </div>
  );
}
