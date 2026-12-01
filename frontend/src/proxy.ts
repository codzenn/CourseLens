import { auth } from "@/auth";

export default auth((request) => {
  if (
    process.env.NODE_ENV !== "production" &&
    process.env.COURSELENS_E2E_TEST_MODE === "true"
  ) {
    return;
  }
  if (!request.auth) {
    const signInUrl = new URL("/signin", request.nextUrl);
    signInUrl.searchParams.set("callbackUrl", request.nextUrl.href);
    return Response.redirect(signInUrl);
  }
});

export const config = {
  // Protect the workspace only: the landing page and /signin stay public.
  matcher: ["/library/:path*", "/courses/:path*"],
};
