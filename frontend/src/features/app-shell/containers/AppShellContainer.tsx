"use client";

import { usePathname } from "next/navigation";
import { type ReactNode, Suspense, useEffect, useState } from "react";

import {
  ConversationList,
  type ConversationListState,
} from "@/features/chat/components/ConversationList";
import { useConversations } from "@/features/chat/containers/ConversationsProvider";
import { groupConversations } from "@/features/chat/groupConversations";
import { getProfile, type StudentProfile } from "@/lib/api/profile";

import { AppShell, MissionLink } from "../components/AppShell";
import { ProfileMenu } from "../components/ProfileMenu";

function activeConversationId(pathname: string): string | null {
  const match = /^\/chat\/([^/]+)/.exec(pathname);
  return match ? decodeURIComponent(match[1]) : null;
}

// usePathname() is dynamic data: with cacheComponents it must sit inside a <Suspense> boundary.
// The fallbacks render the same UI without the "current page" highlight.

function HistoryWithActive(props: { state: ConversationListState; onNavigate: () => void }) {
  const pathname = usePathname();
  return <ConversationList {...props} activeId={activeConversationId(pathname)} />;
}

function MissionLinkWithActive() {
  const pathname = usePathname();
  return <MissionLink active={pathname.startsWith("/mission")} />;
}

export function AppShellContainer({ children }: { children: ReactNode }) {
  const { status, conversations } = useConversations();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [profile, setProfile] = useState<StudentProfile | null>(null);

  useEffect(() => {
    let active = true;
    getProfile()
      .then((value) => active && setProfile(value))
      .catch(() => undefined); // the menu still works without profile data
    return () => {
      active = false;
    };
  }, []);

  const listState: ConversationListState =
    status === "loaded"
      ? { kind: "loaded", groups: groupConversations(conversations) }
      : { kind: status };
  const closeSidebar = () => setSidebarOpen(false);

  return (
    <AppShell
      sidebar={
        <Suspense
          fallback={
            <ConversationList state={listState} activeId={null} onNavigate={closeSidebar} />
          }
        >
          <HistoryWithActive state={listState} onNavigate={closeSidebar} />
        </Suspense>
      }
      missionLink={
        <Suspense fallback={<MissionLink active={false} />}>
          <MissionLinkWithActive />
        </Suspense>
      }
      profileMenu={<ProfileMenu profile={profile} />}
      sidebarOpen={sidebarOpen}
      onToggleSidebar={() => setSidebarOpen((open) => !open)}
      onCloseSidebar={closeSidebar}
    >
      {children}
    </AppShell>
  );
}
