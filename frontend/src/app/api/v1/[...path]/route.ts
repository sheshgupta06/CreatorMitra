import { type NextRequest } from "next/server";

export const dynamic = "force-dynamic";

type RouteContext = {
  params: Promise<{ path: string[] }>;
};

const HOP_BY_HOP_HEADERS = new Set([
  "connection",
  "keep-alive",
  "proxy-authenticate",
  "proxy-authorization",
  "te",
  "trailer",
  "transfer-encoding",
  "upgrade",
  "host",
  "content-length",
]);

const NULL_BODY_STATUSES = new Set([204, 205, 304]);

function resolveBackendInternalUrl(): string {
  return (process.env.BACKEND_INTERNAL_URL?.trim() || "http://127.0.0.1:8000").replace(/\/+$/, "");
}

async function proxyToBackend(
  request: NextRequest,
  context: RouteContext
): Promise<Response> {
  const { path } = await context.params;
  const search = new URL(request.url).search;
  const targetPath = path.map((segment) => encodeURIComponent(segment)).join("/");
  const upstreamUrl = `${resolveBackendInternalUrl()}/api/v1/${targetPath}${search}`;

  const forwardHeaders = new Headers();
  request.headers.forEach((value, key) => {
    if (!HOP_BY_HOP_HEADERS.has(key.toLowerCase())) {
      forwardHeaders.set(key, value);
    }
  });

  const method = request.method.toUpperCase();
  const hasBody = method !== "GET" && method !== "HEAD";
  const body = hasBody ? await request.arrayBuffer() : undefined;

  let upstreamRes: Response;
  try {
    upstreamRes = await fetch(upstreamUrl, {
      method,
      headers: forwardHeaders,
      body: hasBody ? body : undefined,
      redirect: "manual",
    });
  } catch {
    return Response.json(
      {
        error: {
          code: "BACKEND_UNREACHABLE",
          message: "CreatorMitra API service is temporarily unavailable.",
          request_id: request.headers.get("x-request-id") ?? "proxy",
          details: {},
        },
      },
      { status: 502 }
    );
  }

  const responseHeaders = new Headers();
  upstreamRes.headers.forEach((value, key) => {
    const lower = key.toLowerCase();
    if (!HOP_BY_HOP_HEADERS.has(lower) && lower !== "set-cookie" && lower !== "content-encoding") {
      responseHeaders.append(key, value);
    }
  });

  if (typeof upstreamRes.headers.getSetCookie === "function") {
    for (const cookieHeader of upstreamRes.headers.getSetCookie()) {
      responseHeaders.append("Set-Cookie", cookieHeader);
    }
  } else {
    const fallbackCookie = upstreamRes.headers.get("set-cookie");
    if (fallbackCookie) {
      responseHeaders.append("Set-Cookie", fallbackCookie);
    }
  }

  if (NULL_BODY_STATUSES.has(upstreamRes.status) || method === "HEAD") {
    return new Response(null, {
      status: upstreamRes.status,
      headers: responseHeaders,
    });
  }

  const payload = await upstreamRes.arrayBuffer();
  return new Response(payload, {
    status: upstreamRes.status,
    headers: responseHeaders,
  });
}

export async function GET(request: NextRequest, context: RouteContext): Promise<Response> {
  return proxyToBackend(request, context);
}

export async function POST(request: NextRequest, context: RouteContext): Promise<Response> {
  return proxyToBackend(request, context);
}

export async function PUT(request: NextRequest, context: RouteContext): Promise<Response> {
  return proxyToBackend(request, context);
}

export async function PATCH(request: NextRequest, context: RouteContext): Promise<Response> {
  return proxyToBackend(request, context);
}

export async function DELETE(request: NextRequest, context: RouteContext): Promise<Response> {
  return proxyToBackend(request, context);
}

export async function OPTIONS(request: NextRequest, context: RouteContext): Promise<Response> {
  return proxyToBackend(request, context);
}
