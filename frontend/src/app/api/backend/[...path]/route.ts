import type { NextRequest } from "next/server";
import { getToken } from "next-auth/jwt";

type RouteContext = {
  params: Promise<{ path: string[] }>;
};

const DEFAULT_MAX_BODY_BYTES = 25_000_000;

function errorResponse(status: number, code: string, message: string): Response {
  return Response.json(
    { error: { code, message, details: [] } },
    { status },
  );
}

async function readBodyWithLimit(
  request: NextRequest,
  maxBytes: number,
): Promise<ArrayBuffer> {
  const reader = request.body?.getReader();
  if (!reader) return new ArrayBuffer(0);

  const chunks: Uint8Array[] = [];
  let totalBytes = 0;
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    totalBytes += value.byteLength;
    if (totalBytes > maxBytes) {
      await reader.cancel();
      throw new RangeError("Request body exceeds the configured limit.");
    }
    chunks.push(value);
  }

  const body = new Uint8Array(totalBytes);
  let offset = 0;
  for (const chunk of chunks) {
    body.set(chunk, offset);
    offset += chunk.byteLength;
  }
  return body.buffer;
}

async function forward(request: NextRequest, context: RouteContext): Promise<Response> {
  const { path } = await context.params;
  if (path[0] !== "api" || path[1] !== "v1") {
    return errorResponse(404, "not_found", "Backend route was not found.");
  }

  let publicUrl: URL;
  try {
    publicUrl = process.env.AUTH_URL
      ? new URL(process.env.AUTH_URL)
      : request.nextUrl;
    if (!["http:", "https:"].includes(publicUrl.protocol)) {
      return errorResponse(503, "proxy_not_configured", "AUTH_URL must use HTTP or HTTPS.");
    }
  } catch {
    return errorResponse(503, "proxy_not_configured", "AUTH_URL must be a valid absolute URL.");
  }

  if (request.method !== "GET") {
    const origin = request.headers.get("origin");
    const fetchSite = request.headers.get("sec-fetch-site");
    if (!origin || fetchSite === "cross-site") {
      return errorResponse(403, "cross_origin_request", "Cross-origin changes are not allowed.");
    }
    try {
      if (new URL(origin).origin !== publicUrl.origin) {
        return errorResponse(403, "cross_origin_request", "Cross-origin changes are not allowed.");
      }
    } catch {
      return errorResponse(403, "cross_origin_request", "Cross-origin changes are not allowed.");
    }
  }

  if (!process.env.AUTH_SECRET) {
    return errorResponse(
      503,
      "backend_proxy_not_configured",
      "Authentication is not configured for the CourseLens frontend.",
    );
  }
  const sessionToken = await getToken({
    req: request,
    secret: process.env.AUTH_SECRET,
    secureCookie: publicUrl.protocol === "https:",
  });
  const token = sessionToken?.apiAccessToken;
  const expiresAt = sessionToken?.apiAccessTokenExpiresAt;
  if (!token || (expiresAt !== undefined && expiresAt <= Math.floor(Date.now() / 1000))) {
    return errorResponse(401, "authentication_required", "Please sign in again.");
  }

  const backendUrl = process.env.COURSELENS_API_URL ?? "http://127.0.0.1:8000";
  let target: URL;
  try {
    const base = new URL(backendUrl);
    if (!["http:", "https:"].includes(base.protocol)) {
      return errorResponse(500, "invalid_backend_url", "The backend URL must use HTTP or HTTPS.");
    }
    const safePath = path.map((segment) => encodeURIComponent(segment)).join("/");
    target = new URL(`${safePath}${request.nextUrl.search}`, `${base.toString().replace(/\/?$/, "/")}`);
  } catch {
    return errorResponse(500, "invalid_backend_url", "COURSELENS_API_URL is not a valid URL.");
  }

  const headers = new Headers();
  headers.set("Authorization", `Bearer ${token}`);
  const accept = request.headers.get("accept");
  const contentType = request.headers.get("content-type");
  if (accept) headers.set("Accept", accept);
  if (contentType) headers.set("Content-Type", contentType);

  const hasBody = request.method !== "GET" && request.method !== "HEAD";
  const maxBodyBytes = Number(
    process.env.API_PROXY_MAX_BODY_BYTES ?? DEFAULT_MAX_BODY_BYTES,
  );
  if (!Number.isSafeInteger(maxBodyBytes) || maxBodyBytes < 1) {
    return errorResponse(503, "proxy_not_configured", "The API proxy is not configured.");
  }
  const contentLength = Number(request.headers.get("content-length") ?? 0);
  if (contentLength > maxBodyBytes) {
    return errorResponse(413, "request_too_large", "Request body exceeds the configured limit.");
  }
  let body: ArrayBuffer | undefined;
  if (hasBody) {
    try {
      body = await readBodyWithLimit(request, maxBodyBytes);
    } catch (error) {
      if (error instanceof RangeError) {
        return errorResponse(413, "request_too_large", "Request body exceeds the configured limit.");
      }
      throw error;
    }
  }

  let upstream: Response;
  try {
    upstream = await fetch(target, {
      method: request.method,
      headers,
      body,
      cache: "no-store",
      redirect: "manual",
    });
  } catch (error) {
    console.error("CourseLens backend proxy request failed.", error);
    return errorResponse(502, "backend_unavailable", "The CourseLens API could not be reached.");
  }

  const responseHeaders = new Headers();
  for (const name of ["content-type", "cache-control", "x-accel-buffering"]) {
    const value = upstream.headers.get(name);
    if (value) responseHeaders.set(name, value);
  }
  return new Response(upstream.body, {
    status: upstream.status,
    headers: responseHeaders,
  });
}

export const GET = forward;
export const POST = forward;
export const PATCH = forward;
export const DELETE = forward;
