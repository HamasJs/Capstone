import { NextResponse } from "next/server";

const backendUrl = process.env.BACKEND_URL ?? "http://localhost:8000";
type RouteContext = { params: Promise<{ conversationId: string }> };

export async function GET(_: Request, context: RouteContext) {
  const { conversationId } = await context.params;
  const response = await fetch(
    `${backendUrl}/api/v1/memory/${encodeURIComponent(conversationId)}/history`,
    { cache: "no-store" },
  );
  return NextResponse.json(await response.json(), { status: response.status });
}
