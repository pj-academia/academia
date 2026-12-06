import Link from "next/link";
import type { ReactNode } from "react";

import styles from "./AppShell.module.css";

interface AppShellProps {
  sidebar: ReactNode;
  profileMenu: ReactNode;
  missionLink: ReactNode;
  children: ReactNode;
  sidebarOpen: boolean;
  onToggleSidebar: () => void;
  onCloseSidebar: () => void;
}

/** Page frame shared by every screen of the app: history sidebar, top bar and main area. */
export function AppShell({
  sidebar,
  profileMenu,
  missionLink,
  children,
  sidebarOpen,
  onToggleSidebar,
  onCloseSidebar,
}: AppShellProps) {
  return (
    <div className={styles.shell} data-sidebar-open={sidebarOpen}>
      <a href="#main-content" className={styles.skipLink}>
        Saltar al contenido
      </a>

      <aside id="app-sidebar" className={styles.sidebar}>
        <div className={styles.brand}>Academia IA</div>
        <Link href="/chat" className={styles.newChat} onClick={onCloseSidebar}>
          <span aria-hidden="true">＋</span> Nueva conversación
        </Link>
        <nav aria-label="Historial de conversaciones" className={styles.history}>
          {sidebar}
        </nav>
      </aside>

      {sidebarOpen && (
        <button
          type="button"
          className={styles.backdrop}
          aria-label="Cerrar el historial"
          onClick={onCloseSidebar}
        />
      )}

      <div className={styles.content}>
        <header className={styles.topBar}>
          <button
            type="button"
            className={styles.menuButton}
            aria-label={sidebarOpen ? "Cerrar el historial" : "Abrir el historial"}
            aria-expanded={sidebarOpen}
            aria-controls="app-sidebar"
            onClick={onToggleSidebar}
          >
            <svg aria-hidden="true" viewBox="0 0 24 24" width="20" height="20">
              <path d="M4 6h16M4 12h16M4 18h16" fill="none" stroke="currentColor" strokeWidth="2" />
            </svg>
          </button>

          {missionLink}

          <div className={styles.profile}>{profileMenu}</div>
        </header>

        <main id="main-content" className={styles.main} tabIndex={-1}>
          {children}
        </main>
      </div>
    </div>
  );
}

export function MissionLink({ active }: { active: boolean }) {
  return (
    <Link href="/mission" className={styles.mission} aria-current={active ? "page" : undefined}>
      <span aria-hidden="true">🎯</span> Misión diaria
    </Link>
  );
}
