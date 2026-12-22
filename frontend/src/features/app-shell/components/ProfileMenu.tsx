"use client";

import Link from "next/link";
import { useEffect, useId, useRef, useState } from "react";

import type { StudentProfile } from "@/lib/api/profile";

import styles from "./ProfileMenu.module.css";

interface ProfileMenuProps {
  profile: StudentProfile | null;
}

function initials(name: string): string {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase())
    .join("");
}

/** Disclosure menu: Escape or a click outside closes it and returns focus to the button. */
export function ProfileMenu({ profile }: ProfileMenuProps) {
  const [open, setOpen] = useState(false);
  const panelId = useId();
  const rootRef = useRef<HTMLDivElement>(null);
  const buttonRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!open) return;

    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setOpen(false);
        buttonRef.current?.focus();
      }
    }
    function handlePointerDown(event: PointerEvent) {
      if (!rootRef.current?.contains(event.target as Node)) setOpen(false);
    }

    document.addEventListener("keydown", handleKeyDown);
    document.addEventListener("pointerdown", handlePointerDown);
    return () => {
      document.removeEventListener("keydown", handleKeyDown);
      document.removeEventListener("pointerdown", handlePointerDown);
    };
  }, [open]);

  const name = profile?.displayName ?? "";

  return (
    <div ref={rootRef} className={styles.root}>
      <button
        ref={buttonRef}
        type="button"
        className={styles.avatar}
        aria-label="Menú de perfil"
        aria-expanded={open}
        aria-controls={panelId}
        onClick={() => setOpen((value) => !value)}
      >
        <span aria-hidden="true">{initials(name) || "?"}</span>
      </button>

      {open && (
        <div id={panelId} className={styles.panel}>
          {profile && (
            <div className={styles.header}>
              <p className={styles.name}>{profile.displayName}</p>
              <p className={styles.level}>
                {profile.level
                  ? `Nivel estimado: ${profile.level}`
                  : "Nivel pendiente de la prueba"}
              </p>
            </div>
          )}
          <ul className={styles.items}>
            <li>
              <Link href="/memories" className={styles.item} onClick={() => setOpen(false)}>
                Lo que recuerdo de ti
              </Link>
            </li>
            <li>
              <button
                type="button"
                className={styles.item}
                disabled
                title="Disponible con el inicio de sesión"
              >
                Cerrar sesión
              </button>
            </li>
          </ul>
        </div>
      )}
    </div>
  );
}
