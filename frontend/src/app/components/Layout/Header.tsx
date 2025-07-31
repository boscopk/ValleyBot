'use client';

import Image from 'next/image';
import Link from 'next/link';
import { useAuth } from '@/app/context/AuthContext';
import ProfileMenu from '../ProfileMenu';
import styles from './Header.module.css';

export default function Header() {
  const { user } = useAuth();

  return (
    <header className={styles.header}>
      <div className={styles.logoContainer}>
        <Link href="/" className={styles.logo}>
          <Image
            src="/images/valley-bot-logo.png"
            alt="Valley Bot"
            width={40}
            height={40}
          />
          <span>Valley Bot</span>
        </Link>
      </div>

      <div className={styles.rightSection}>
        {user && (
          <>
            <Link href="/support" className={styles.supportButton}>
              <i className="fas fa-heart"></i>
              <span>Ajude o Projeto</span>
            </Link>
            <ProfileMenu />
          </>
        )}
      </div>
    </header>
  );
}
