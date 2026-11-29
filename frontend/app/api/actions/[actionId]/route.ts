import { NextRequest, NextResponse } from "next/server";

const backendUrl = process.env.BACKEND_URL ?? "http://localhost:8000";

export async function POST(
  request: NextRequest,
  { params }: { params: Promise<{ actionId: string }> },
) {
  const { actionId } = await params;
  const response = await fetch(
    `${backendUrl}/api/v1/actions/${encodeURIComponent(actionId)}/decision`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: await request.text(),
      cache: "no-store",
    },
  );
  return NextResponse.json(await response.json(), { status: response.status });
}
