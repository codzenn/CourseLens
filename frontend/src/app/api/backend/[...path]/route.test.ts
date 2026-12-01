import { NextRequest } from "next/server";
import { afterEach, describe, expect, it, vi } from "vitest";
import { getToken } from "next-auth/jwt";
import { POST, GET } from "@/app/api/backend/[...path]/route";

vi.mock("next-auth/jwt", () => ({ getToken: vi.fn() }));

const originalAuthSecret = process.env.AUTH_SECRET;
const originalAuthUrl = process.env.AUTH_URL;
const originalApiUrl = process.env.COURSELENS_API_URL;
const originalMaxBodyBytes = process.env.API_PROXY_MAX_BODY_BYTES;
const routeContext = {
  params: Promise.resolve({ path: ["api", "v1", "courses"] }),
};

afterEach(() => {
  vi.unstubAllGlobals();
  vi.mocked(getToken).mockReset();
  if (originalAuthSecret === undefined) delete process.env.AUTH_SECRET;
  else process.env.AUTH_SECRET = originalAuthSecret;
  if (originalAuthUrl === undefined) delete process.env.AUTH_URL;
  else process.env.AUTH_URL = originalAuthUrl;
  if (originalApiUrl === undefined) delete process.env.COURSELENS_API_URL;
  else process.env.COURSELENS_API_URL = originalApiUrl;
  if (originalMaxBodyBytes === undefined) delete process.env.API_PROXY_MAX_BODY_BYTES;
  else process.env.API_PROXY_MAX_BODY_BYTES = originalMaxBodyBytes;
});

describe("server-side API proxy", () => {
  it("forwards the signed-in user's access token only to the backend", async () => {
    process.env.AUTH_SECRET = "test-auth-secret";
    process.env.COURSELENS_API_URL = "http://api.test";
    vi.mocked(getToken).mockResolvedValue({
      apiAccessToken: "private-test-token",
      apiAccessTokenExpiresAt: Math.floor(Date.now() / 1000) + 60,
    });
    const upstreamFetch = vi.fn().mockResolvedValue(
      Response.json({ data: [] }),
    );
    vi.stubGlobal("fetch", upstreamFetch);

    const response = await GET(
      new NextRequest("http://localhost:3000/api/backend/api/v1/courses"),
      routeContext,
    );

    const requestInit = upstreamFetch.mock.calls[0][1] as RequestInit;
    expect(new Headers(requestInit.headers).get("Authorization")).toBe(
      "Bearer private-test-token",
    );
    expect(response.headers.get("Authorization")).toBeNull();
    expect(response.status).toBe(200);
  });

  it("rejects state-changing requests without a same-origin browser origin", async () => {
    const upstreamFetch = vi.fn();
    vi.stubGlobal("fetch", upstreamFetch);

    const response = await POST(
      new NextRequest("http://localhost:3000/api/backend/api/v1/courses", {
        method: "POST",
        body: JSON.stringify({ title: "Not allowed" }),
        headers: { "content-type": "application/json" },
      }),
      routeContext,
    );

    expect(response.status).toBe(403);
    expect(upstreamFetch).not.toHaveBeenCalled();
  });

  it("uses the configured public origin when the app is behind a reverse proxy", async () => {
    process.env.AUTH_URL = "https://courselens.tech";
    process.env.AUTH_SECRET = "test-auth-secret";
    vi.mocked(getToken).mockResolvedValue({
      apiAccessToken: "private-test-token",
      apiAccessTokenExpiresAt: Math.floor(Date.now() / 1000) + 60,
    });
    const upstreamFetch = vi.fn().mockResolvedValue(
      Response.json({ data: [] }),
    );
    vi.stubGlobal("fetch", upstreamFetch);

    const response = await POST(
      new NextRequest("http://0.0.0.0:3000/api/backend/api/v1/courses", {
        method: "POST",
        body: JSON.stringify({ title: "Test course" }),
        headers: {
          origin: "https://courselens.tech",
          "sec-fetch-site": "same-origin",
          "content-type": "application/json",
        },
      }),
      routeContext,
    );

    expect(response.status).toBe(200);
    expect(upstreamFetch).toHaveBeenCalledOnce();
    expect(vi.mocked(getToken)).toHaveBeenCalledWith(
      expect.objectContaining({ secureCookie: true }),
    );
  });

  it("still rejects changes from a different origin behind a reverse proxy", async () => {
    process.env.AUTH_URL = "https://courselens.tech";
    const upstreamFetch = vi.fn();
    vi.stubGlobal("fetch", upstreamFetch);

    const response = await POST(
      new NextRequest("http://0.0.0.0:3000/api/backend/api/v1/courses", {
        method: "POST",
        body: JSON.stringify({ title: "Not allowed" }),
        headers: {
          origin: "https://attacker.example",
          "sec-fetch-site": "same-origin",
          "content-type": "application/json",
        },
      }),
      routeContext,
    );

    expect(response.status).toBe(403);
    expect(upstreamFetch).not.toHaveBeenCalled();
  });

  it("does not proxy requests without a valid signed-in API token", async () => {
    process.env.AUTH_SECRET = "test-auth-secret";
    vi.mocked(getToken).mockResolvedValue(null);
    const upstreamFetch = vi.fn();
    vi.stubGlobal("fetch", upstreamFetch);

    const response = await GET(
      new NextRequest("http://localhost:3000/api/backend/api/v1/courses"),
      routeContext,
    );

    expect(response.status).toBe(401);
    expect(upstreamFetch).not.toHaveBeenCalled();
  });

  it("rejects oversized request bodies before forwarding them", async () => {
    process.env.AUTH_SECRET = "test-auth-secret";
    process.env.API_PROXY_MAX_BODY_BYTES = "4";
    vi.mocked(getToken).mockResolvedValue({
      apiAccessToken: "private-test-token",
      apiAccessTokenExpiresAt: Math.floor(Date.now() / 1000) + 60,
    });
    const upstreamFetch = vi.fn();
    vi.stubGlobal("fetch", upstreamFetch);

    const response = await POST(
      new NextRequest("http://localhost:3000/api/backend/api/v1/courses", {
        method: "POST",
        body: "12345",
        headers: {
          origin: "http://localhost:3000",
          "sec-fetch-site": "same-origin",
          "content-length": "5",
        },
      }),
      routeContext,
    );

    expect(response.status).toBe(413);
    expect(upstreamFetch).not.toHaveBeenCalled();
  });
});
