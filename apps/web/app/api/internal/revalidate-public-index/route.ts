import { timingSafeEqual } from "node:crypto";
import { revalidatePath, revalidateTag } from "next/cache";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

function matchesSecret(provided: string, expected: string): boolean {
  const providedBytes = Buffer.from(provided);
  const expectedBytes = Buffer.from(expected);
  return (
    providedBytes.length === expectedBytes.length &&
    timingSafeEqual(providedBytes, expectedBytes)
  );
}

export async function POST(request: Request): Promise<Response> {
  const secret = process.env.PUBLIC_INDEX_REVALIDATION_SECRET;
  if (!secret) {
    return Response.json({ error: "Projection revalidation is not configured" }, { status: 503 });
  }

  const authorization = request.headers.get("authorization") ?? "";
  const provided = authorization.startsWith("Bearer ") ? authorization.slice(7) : "";
  if (!matchesSecret(provided, secret)) {
    return Response.json({ error: "Unauthorized" }, { status: 401 });
  }

  revalidateTag("public-sitemap", { expire: 0 });
  revalidatePath("/sitemap.xml");
  return Response.json({ revalidated: true }, { headers: { "Cache-Control": "no-store" } });
}
