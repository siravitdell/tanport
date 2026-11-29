"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { useUser } from "@/components/AuthProvider";
import { Logo } from "@/components/Logo";
import { ThemeToggle } from "@/components/ThemeToggle";
import type { QuotesResponse, StatusResponse } from "@/lib/api";
import { formatShortDate, formatTime } from "@/lib/dates";
import { bangkokToday } from "@/lib/calendar";
import { bangkokDateOf } from "@/lib/earnings";
import { formatDecimal } from "@/lib/format";
import { useApi } from "@/lib/use-api";

const NAV: Array<{ href: string; label: string }> = [
  { href: "/", label: "ปฏิทิน" },
  { href: "/income", label: "รายได้ปันผล" },
  { href: "/portfolio", label: "พอร์ต" },
];

export function Header() {
  const pathname = usePathname();
  const user = useUser();
  const { data: quotes } = useApi<QuotesResponse>("/api/quotes");
  const { data: status } = useApi<StatusResponse>("/api/status");
  const onSettings = pathname.startsWith("/settings");

  return (
    <header className="border-b border-line bg-surface">
      <div className="mx-auto flex max-w-[1400px] flex-wrap items-center gap-x-6 gap-y-2 px-4 py-3 sm:px-8 md:h-[72px] md:flex-nowrap md:py-0">
        <Link href="/" className="mr-auto flex items-center gap-3 text-xl font-bold md:mr-0">
          <Logo />
          TanPort
        </Link>

        {/* phones: its own row under the logo */}
        <nav
          className="order-last flex w-full items-center gap-1 whitespace-nowrap md:order-none md:mx-auto md:w-auto"
          aria-label="หลัก"
        >
          {NAV.map((item) => {
            const active = item.href === "/" ? pathname === "/" : pathname.startsWith(item.href);
            return (
              <Link
                key={item.href}
                href={item.href}
                aria-current={active ? "page" : undefined}
                className={
                  active
                    ? "rounded-xl bg-hero px-4 py-2 font-semibold text-hero-ink"
                    : "rounded-xl px-4 py-2 font-medium text-ink-2 hover:bg-surface-2"
                }
              >
                {item.label}
              </Link>
            );
          })}
        </nav>

        <div className="flex items-center gap-3">
          <SyncNote quotes={quotes} status={status} />
          <Link
            href="/settings"
            aria-label="ตั้งค่า"
            aria-current={onSettings ? "page" : undefined}
            title={user ? `ตั้งค่า · ${user.email}` : "ตั้งค่า"}
            className={`grid size-10 place-items-center rounded-xl border ${
              onSettings ? "border-ink bg-surface-2 text-ink" : "border-line-strong bg-surface text-ink hover:bg-surface-2"
            }`}
          >
            <GearIcon />
          </Link>
          <ThemeToggle />
        </div>
      </div>
    </header>
  );
}

/** "ซิงก์ล่าสุด 11:20 น. · 1 USD = 33.98 บาท" (mockup), plus a warning when a job is failing. */
function SyncNote({ quotes, status }: { quotes: QuotesResponse | undefined; status: StatusResponse | undefined }) {
  const parts: string[] = [];
  if (status?.last_sync_utc) {
    const at = status.last_sync_utc;
    const day = bangkokDateOf(at); // only rendered client-side (status comes from a fetch)
    const today = day === bangkokToday();
    parts.push(`ซิงก์ล่าสุด ${today ? "" : `${formatShortDate(day)} `}${formatTime(at)} น.`);
  }
  if (quotes?.fx) {
    const rate = `1 USD = ${formatDecimal(quotes.fx.usd_thb, 2)} บาท`;
    parts.push(quotes.fx.is_fallback ? `${rate} (เรท ${formatShortDate(quotes.fx.rate_date)})` : rate);
  }
  const failing = status?.jobs.filter((j) => j.last_error) ?? [];
  if (!parts.length && !failing.length) return null;
  return (
    <p className="num hidden items-center gap-2 text-sm text-muted lg:flex">
      {parts.join(" · ")}
      {failing.length > 0 && (
        <Link
          href="/settings#status"
          className="font-sans text-down underline"
          title={failing.map((j) => j.id).join(", ")}
        >
          ⚠ ซิงก์มีปัญหา {failing.length} รายการ
        </Link>
      )}
    </p>
  );
}
function GearIcon() {
  return (
    <svg viewBox="0 0 24 24" className="size-5" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden>
      <circle cx="12" cy="12" r="3" />
      <path
        d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"
        strokeLinejoin="round"
      />
    </svg>
  );
}