import type { ReactNode } from "react";

import { AppShellContainer } from "@/features/app-shell/containers/AppShellContainer";
import { ConversationsProvider } from "@/features/chat/containers/ConversationsProvider";

/** Every screen in the (app) group shares the sidebar, the top bar and the conversation list. */
export default function AppLayout({ children }: { children: ReactNode }) {
  return (
    <ConversationsProvider>
      <AppShellContainer>{children}</AppShellContainer>
    </ConversationsProvider>
  );
}
