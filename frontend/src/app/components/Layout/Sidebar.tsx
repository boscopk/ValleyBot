'use client';

import { useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import ChatActions from '../ChatActions';
import styles from './Sidebar.module.css';

interface Chat {
  id: string;
  title: string;
  last_message?: string;
  created_at: string;
}

interface SidebarProps {
  chats: Chat[];
  currentChatId?: string;
  onNewChat: () => void;
  onChatSelect: (chatId: string) => void;
  onChatRename: (chatId: string, newTitle: string) => void;
  onChatDelete: (chatId: string) => void;
}

export default function Sidebar({
  chats,
  currentChatId,
  onNewChat,
  onChatSelect,
  onChatRename,
  onChatDelete,
}: SidebarProps) {
  const [isCollapsed, setIsCollapsed] = useState(false);
  const router = useRouter();

  const handleNewChat = () => {
    onNewChat();
    router.push('/');
  };

  return (
    <aside className={`${styles.sidebar} ${isCollapsed ? styles.collapsed : ''}`}>
      <div className={styles.sidebarHeader}>
        <button
          className={styles.collapseButton}
          onClick={() => setIsCollapsed(!isCollapsed)}
          aria-label={isCollapsed ? 'Expandir' : 'Recolher'}
        >
          <i className={`fas fa-chevron-${isCollapsed ? 'right' : 'left'}`}></i>
        </button>
        <button className={styles.newChatButton} onClick={handleNewChat}>
          <i className="fas fa-plus"></i>
          {!isCollapsed && <span>Nova Conversa</span>}
        </button>
      </div>

      <div className={styles.chatList}>
        {chats.map((chat) => (
          <div
            key={chat.id}
            className={`${styles.chatItem} ${
              chat.id === currentChatId ? styles.active : ''
            }`}
          >
            <button
              className={styles.chatButton}
              onClick={() => onChatSelect(chat.id)}
            >
              <i className="fas fa-comments"></i>
              {!isCollapsed && (
                <div className={styles.chatInfo}>
                  <span className={styles.chatTitle}>{chat.title}</span>
                  {chat.last_message && (
                    <span className={styles.lastMessage}>
                      {chat.last_message}
                    </span>
                  )}
                </div>
              )}
            </button>
            {!isCollapsed && (
              <ChatActions
                chatId={chat.id}
                chatTitle={chat.title}
                onRename={onChatRename}
                onDelete={onChatDelete}
              />
            )}
          </div>
        ))}
      </div>

      <div className={styles.sidebarFooter}>
        <Link href="/support" className={styles.footerButton}>
          <i className="fas fa-heart"></i>
          {!isCollapsed && <span>Ajude o Projeto</span>}
        </Link>
      </div>
    </aside>
  );
}
