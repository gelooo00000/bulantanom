"use client";

import { useRouter } from "next/navigation";
import { LoaderCircle } from "lucide-react";
import { useEffect, useRef, type ReactNode } from "react";

import { DASHBOARD_BY_ROLE } from "@/lib/auth/constants";
import { useAuth } from "@/lib/auth/auth-context";
import { hasSignedOutReason } from "@/lib/auth/signed-out-reason";
import type { Role } from "@/lib/auth/types";

export function RequireRole({ role, children }: { role: Role | Role[]; children: ReactNode }) {
  const roles = Array.isArray(role) ? role : [role];
  const { currentUser, loading, signedOutTo } = useAuth();
  const router = useRouter();
  // Whether this page ever had a signed-in user. A session that expires while
  // in use goes to /login so the user can sign straight back in; arriving with
  // no session at all - a reopened browser restoring a dashboard tab - goes to
  // the landing page instead.
  const hadSession = useRef(false);

  useEffect(() => {
    if (currentUser) hadSession.current = true;
    if (loading) return;
    if (!currentUser) {
      // A deliberate logout names where to go (Log out returns to the
      // landing page); otherwise an ended session goes to sign in again.
      // So does one another device ended while this tab was away: the
      // sign-in page explains why, even on the first load after it.
      const toLogin = hadSession.current || hasSignedOutReason();
      router.replace(signedOutTo ?? (toLogin ? "/login" : "/"));
      return;
    }
    if (!roles.includes(currentUser.role)) {
      router.replace(DASHBOARD_BY_ROLE[currentUser.role]);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [loading, currentUser, roles.join(), router, signedOutTo]);

  if (loading || !currentUser || !roles.includes(currentUser.role)) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <LoaderCircle className="text-primary size-6 animate-spin" />
      </div>
    );
  }

  return <>{children}</>;
}
