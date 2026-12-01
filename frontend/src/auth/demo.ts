export function demoTokenProvider(baseUrl: string): () => Promise<string> {
  let session: { access_token: string; expires_at: number } | null = null;
  let pending: Promise<string> | null = null;
  return async () => {
    if (session && session.expires_at * 1000 > Date.now() + 60_000) return session.access_token;
    if (!pending) {
      const previous = session && session.expires_at * 1000 > Date.now() ? session.access_token : "";
      pending = fetch(`${baseUrl}/auth/demo-session`, {
        method: "POST",
        headers: previous ? { Authorization: `Bearer ${previous}` } : {},
        signal: AbortSignal.timeout(10_000),
      }).then(async (response) => {
        if (!response.ok) throw new Error("Demo access is temporarily unavailable. Please retry.");
        session = await response.json();
        if (!session?.access_token || !Number.isFinite(session.expires_at)) {
          throw new Error("Demo access could not be verified. Please retry.");
        }
        return session.access_token;
      }).finally(() => { pending = null; });
    }
    return pending;
  };
}
