import { NextRequest, NextResponse } from "next/server";

const backendUrl = process.env.BACKEND_URL ?? "http://localhost:8000";

export async function DELETE(
  _request: NextRequest,
  { params }: { params: Promise<{ conversationId: string; key: string }> },
) {
  const { conversationId, key } = await params;
  const response = await fetch(
    `${backendUrl}/api/v1/memory/${encodeURIComponent(conversationId)}/preferences/${encodeURIComponent(key)}`,
    { method: "DELETE", cache: "no-store" },
  );
  if (response.status === 204) return new NextResponse(null, { status: 204 });
  return NextResponse.json(await response.json(), { status: response.status });
}
