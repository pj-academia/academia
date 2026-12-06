import { Suspense } from "react";

import { ChatRoute } from "@/features/chat/containers/ChatContainer";

export default function ConversationPage() {
  // The conversation id comes from the URL (dynamic data), so it streams in after the shell.
  return (
    <Suspense fallback={<p style={{ textAlign: "center" }}>Cargando conversación…</p>}>
      <ChatRoute />
    </Suspense>
  );
}
