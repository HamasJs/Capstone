import { NextRequest, NextResponse } from "next/server";

export async function POST(request: NextRequest) {
  const backendUrl = process.env.BACKEND_URL ?? "http://localhost:8000";
  const body: unknown = await request.json();
  const requestBody = JSON.stringify(body);

  for (let attempt = 0; attempt < 2; attempt += 1) {
    try {
      const response = await fetch(`${backendUrl}/api/v1/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: requestBody,
        cache: "no-store",
      });
      if ([502, 503, 504].includes(response.status) && attempt === 0) {
        await new Promise((resolve) => setTimeout(resolve, 500));
        continue;
      }
      const payload: unknown = await response.json();
      return NextResponse.json(payload, { status: response.status });
    } catch {
      if (attempt === 0) {
        await new Promise((resolve) => setTimeout(resolve, 500));
        continue;
      }
    }
  }

  return NextResponse.json(
    { detail: "The service is temporarily unavailable. Please try again." },
    { status: 503 },
  );
}
