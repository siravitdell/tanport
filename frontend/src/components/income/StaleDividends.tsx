"use client";

import Link from "next/link";

import { DIVIDENDS_STALE_DAYS, type StatusResponse } from "@/lib/api";
import { daysSince, formatShortDate } from "@/lib/dates";
import { useApi } from "@/lib/use-api";

/** Says which holdings' dividend data is old instead of silently showing it (shared free quota). */
export function StaleDividends() {
  const { data } = useApi<StatusResponse>("/api/status");
  const stale = data?.dividends.filter(
    (d) => !d.last_sync_utc || daysSince(d.last_sync_utc) >= DIVIDENDS_STALE_DAYS,
  );
  if (!stale?.length) return null;
  return (
    <p role="status" className="rounded-xl border border-line bg-surface px-4 py-3 text-sm text-ink-2">
      ข้อมูลปันผลของ{" "}
      {stale
        .map((d) => `${d.ticker} (${d.last_sync_utc ? formatShortDate(d.last_sync_utc.slice(0, 10)) : "ยังไม่เคยดึง"})`)
        .join(", ")}{" "}
      อาจยังไม่ล่าสุด ·{" "}
      <Link href="/settings#status" className="underline">
        สถานะข้อมูล
      </Link>
    </p>
  );
}
