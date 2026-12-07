import { VisitorChatPanel } from "@/components/chat/visitor-chat-panel";

export default async function PublicAssistantPage({
  params,
}: {
  params: Promise<{ token: string }>;
}) {
  const { token } = await params;
  return (
    <main className="min-h-screen bg-slate-100 p-4 sm:p-6">
      <VisitorChatPanel token={token} />
    </main>
  );
}
