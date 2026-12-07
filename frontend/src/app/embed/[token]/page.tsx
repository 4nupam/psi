import { VisitorChatPanel } from "@/components/chat/visitor-chat-panel";

export default async function EmbeddedAssistantPage({
  params,
}: {
  params: Promise<{ token: string }>;
}) {
  const { token } = await params;
  return (
    <main className="h-screen w-full overflow-hidden bg-white">
      <VisitorChatPanel token={token} embedded />
    </main>
  );
}
