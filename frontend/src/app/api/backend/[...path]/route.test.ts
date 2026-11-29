import { NextRequest } from "next/server";
import { afterEach, describe, expect, it, vi } from "vitest";
import { POST, GET } from "@/app/api/backend/[...path]/route";

const originalToken = process.env.API_BEARER_TOKEN;
const originalApiUrl = process.env.COURSELENS_API_URL;
const routeContext = {
  params: Promise.resolve({ path: ["api", "v1", "courses"] }),
};

afterEach(() => {
  vi.unstubAllGlobals();
  if (originalToken === undefined) delete process.env.API_BEARER_TOKEN;
  else process.env.API_BEARER_TOKEN = originalToken;
  if (originalApiUrl === undefined) delete process.env.COURSELENS_API_URL;
  else process.env.COURSELENS_API_URL = originalApiUrl;
});

describe("server-side API proxy", () => {
  it("injects the bearer credential only into the upstream request", async () => {
    process.env.API_BEARER_TOKEN = "private-test-token";
    process.env.COURSELENS_API_URL = "http://api.test";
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
    process.env.API_BEARER_TOKEN = "private-test-token";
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
});
