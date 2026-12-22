import { motion } from "framer-motion";
import { ArrowRight, ShieldCheck, Sparkles, UserCheck } from "lucide-react";
import { Link } from "react-router-dom";

import { Card } from "../components/Card";
import { useAuth } from "../hooks/useAuth";

const HIGHLIGHTS = [
  {
    icon: ShieldCheck,
    title: "Session security",
    description:
      "httpOnly JWT cookies with automatic refresh rotation, CSRF protection, and login rate limiting.",
  },
  {
    icon: UserCheck,
    title: "Account management",
    description:
      "Email verification, password reset and change, avatar upload validation, and multiple addresses.",
  },
  {
    icon: Sparkles,
    title: "Ready for catalog and agent",
    description:
      "Design tokens and light/dark themes are in place for the storefront, dashboard, and Ollama assistant.",
  },
];

export function HomePage() {
  const { user } = useAuth();

  return (
    <div className="space-y-10">
      <motion.section
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.3 }}
        className="rounded-3xl border border-line bg-surface p-8 sm:p-12"
      >
        <div className="max-w-2xl space-y-5">
          <p className="text-xs font-semibold uppercase tracking-widest text-accent">
            Phase 1 Foundation
          </p>
          <h1 className="text-3xl font-semibold tracking-tight text-ink sm:text-5xl">
            Thoughtful shopping, backed by clean engineering.
          </h1>
          <p className="text-base leading-relaxed text-ink-muted">
            Kora Market starts with secure authentication, profile management, and a consistent
            design system. The product catalog, cart, admin dashboard, and local AI assistant build
            on top of this base.
          </p>
          <div className="flex flex-wrap gap-3 pt-2">
            {user ? (
              <Link
                to="/account"
                className="inline-flex items-center gap-2 rounded-lg bg-accent px-5 py-2.5 text-sm font-medium text-white transition-colors hover:bg-accent-hover"
              >
                <span>Open your account</span>
                <ArrowRight className="h-4 w-4" />
              </Link>
            ) : (
              <>
                <Link
                  to="/register"
                  className="inline-flex items-center gap-2 rounded-lg bg-accent px-5 py-2.5 text-sm font-medium text-white transition-colors hover:bg-accent-hover"
                >
                  <span>Create an account</span>
                  <ArrowRight className="h-4 w-4" />
                </Link>
                <Link
                  to="/login"
                  className="inline-flex items-center gap-2 rounded-lg border border-line-strong bg-surface px-5 py-2.5 text-sm font-medium text-ink transition-colors hover:bg-surface-muted"
                >
                  Sign in
                </Link>
              </>
            )}
          </div>
        </div>
      </motion.section>

      <section className="grid gap-4 md:grid-cols-3">
        {HIGHLIGHTS.map((item) => {
          const Icon = item.icon;
          return (
            <Card key={item.title} className="space-y-3">
              <div className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-accent-soft text-accent">
                <Icon className="h-5 w-5" />
              </div>
              <h2 className="text-base font-semibold text-ink">{item.title}</h2>
              <p className="text-sm leading-relaxed text-ink-muted">{item.description}</p>
            </Card>
          );
        })}
      </section>
    </div>
  );
}
