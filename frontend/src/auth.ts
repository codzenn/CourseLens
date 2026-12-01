import NextAuth from "next-auth";
import type { Provider } from "next-auth/providers";

const issuer = process.env.OIDC_ISSUER;
const clientId = process.env.OIDC_CLIENT_ID;
const clientSecret = process.env.OIDC_CLIENT_SECRET;
const audience = process.env.OIDC_AUDIENCE;
const audienceParameter = process.env.OIDC_AUDIENCE_PARAMETER ?? "audience";

const oidcProvider: Provider = {
  id: "courselens-oidc",
  name: "CourseLens sign-in",
  type: "oidc",
  issuer,
  clientId,
  clientSecret,
  checks: ["pkce", "state", "nonce"],
  authorization: {
    params: {
      scope: "openid profile email",
      ...(audience ? { [audienceParameter]: audience } : {}),
    },
  },
};

export const { handlers, auth, signIn, signOut } = NextAuth({
  providers: [oidcProvider],
  secret: process.env.AUTH_SECRET,
  pages: {
    signIn: "/signin",
  },
  session: {
    strategy: "jwt",
    maxAge: 60 * 60,
  },
  callbacks: {
    jwt({ token, account }) {
      if (account) {
        token.apiAccessToken = account.access_token;
        token.apiAccessTokenExpiresAt = account.expires_at;
      }
      return token;
    },
    session({ session }) {
      return session;
    },
  },
});
