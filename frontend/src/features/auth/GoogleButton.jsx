import { authApi } from "../../api/authApi";
import { useAuth } from "../../hooks/useAuth";

export function GoogleButton({ label = "Continue with Google" }) {
  const { googleOAuthEnabled, googleOAuthStartUrl } = useAuth();

  if (!googleOAuthEnabled) {
    return null;
  }

  return (
    <div className="space-y-4">
      <div className="relative flex items-center">
        <div className="flex-1 border-t border-line" />
        <span className="px-3 text-xs uppercase tracking-wider text-ink-subtle">or</span>
        <div className="flex-1 border-t border-line" />
      </div>
      <a
        href={googleOAuthStartUrl || authApi.googleStartUrl()}
        className="flex h-10 w-full items-center justify-center gap-2 rounded-lg border border-line-strong bg-surface px-4 text-sm font-medium text-ink transition-colors hover:bg-surface-muted"
      >
        <svg className="h-4 w-4" viewBox="0 0 24 24" aria-hidden="true">
          <path
            fill="#4285F4"
            d="M23.5 12.27c0-.79-.07-1.54-.2-2.27H12v4.51h6.47a5.54 5.54 0 0 1-2.4 3.63v3h3.87c2.26-2.08 3.56-5.15 3.56-8.87Z"
          />
          <path
            fill="#34A853"
            d="M12 24c3.24 0 5.95-1.08 7.94-2.91l-3.87-3c-1.08.72-2.45 1.15-4.07 1.15-3.13 0-5.78-2.11-6.73-4.96H1.28v3.09A12 12 0 0 0 12 24Z"
          />
          <path
            fill="#FBBC05"
            d="M5.27 14.28a7.17 7.17 0 0 1 0-4.56V6.63H1.28a12 12 0 0 0 0 10.74l3.99-3.09Z"
          />
          <path
            fill="#EA4335"
            d="M12 4.76c1.76 0 3.34.61 4.58 1.8l3.44-3.44C17.95 1.19 15.24 0 12 0A12 12 0 0 0 1.28 6.63l3.99 3.09c.95-2.85 3.6-4.96 6.73-4.96Z"
          />
        </svg>
        <span>{label}</span>
      </a>
    </div>
  );
}
