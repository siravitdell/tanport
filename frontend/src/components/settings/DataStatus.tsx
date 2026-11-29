"use client";

import { DIVIDENDS_STALE_DAYS, type StatusResponse } from "@/lib/api";
import { daysSince, formatAgo, formatDate, formatShortDate, formatTime } from "@/lib/dates";
import { useApi } from "@/lib/use-api";

const JOBS: Record<string, string> = {
  sync_quotes: "ราคาล่าสุด (ทุก 5 นาที ช่วงตลาดเปิด)",
  sync_daily_close: "ราคาปิดรายวัน (05:30)",
  sync_daily_close_catchup: "ราคาปิดรายวัน รอบซ้ำ (08:30)",
  sync_dividends: "ปันผล (06:00, Alpha Vantage)",
  sync_earnings: "ปฏิทินงบ (06:00)",
  sync_macro: "FOMC / CPI / NFP (06:00)",
  sync_news: "ข่าว (ทุก 30 นาที)",
  sync_fx: "อัตราแลกเปลี่ยน ธปท. (18:30)",
  sync_fx_startup: "อัตราแลกเปลี่ยน ตอนเปิด worker",
  cleanup_sessions: "ล้าง session ที่หมดอายุ (04:00)",
};

function when(iso: string): string {
  return `${formatShortDate(iso.slice(0, 10))} ${formatTime(iso)} น. (${formatAgo(iso)})`;
}

/** When each job last worked and how old each kind of data is (free quotas can make it lag). */
export function DataStatus() {
  const { data, error } = useApi<StatusResponse>("/api/status");
  const stale = data?.dividends.filter(
    (d) => !d.last_sync_utc || daysSince(d.last_sync_utc) >= DIVIDENDS_STALE_DAYS,
  );
  return (
    <section id="status" className="scroll-mt-6 rounded-2xl border border-line bg-surface p-5 sm:p-6">
      <h2 className="text-lg font-bold">สถานะข้อมูล</h2>
      <p className="mt-1 text-sm text-muted">
        job ทำงานเฉพาะตอนที่ worker เปิดอยู่ (<code>make dev</code>) ถ้าปิดเครื่องไว้ ข้อมูลจะอัปเดตเมื่อเปิดอีกครั้ง
      </p>
      {error && <p className="mt-3 text-sm text-down">โหลดสถานะไม่ได้: {error.message}</p>}
      {!data ? (
        !error && <p className="mt-4 text-sm text-muted">กำลังโหลด…</p>
      ) : (
        <>
          <dl className="mt-4 grid gap-x-6 gap-y-1 text-sm sm:grid-cols-[auto_1fr]">
            <dt className="text-muted">ราคาปิดล่าสุด</dt>
            <dd className="num">{data.prices_latest_date ? formatDate(data.prices_latest_date) : "–"}</dd>
            <dt className="text-muted">อัตราแลกเปลี่ยนล่าสุด</dt>
            <dd className="num">{data.fx_latest_date ? formatDate(data.fx_latest_date) : "–"}</dd>
            <dt className="text-muted">ข่าวล่าสุด</dt>
            <dd className="num">{data.news_latest_utc ? when(data.news_latest_utc) : "–"}</dd>
            <dt className="text-muted">ปันผล (ต่อหุ้น)</dt>
            <dd>
              {stale && stale.length > 0 ? (
                <span className="text-down">
                  เก่ากว่า {DIVIDENDS_STALE_DAYS} วัน: {stale.map((d) => d.ticker).join(", ")}
                </span>
              ) : (
                "อัปเดตครบ"
              )}
              <span className="block text-xs text-muted">
                quota ฟรีของ Alpha Vantage 25 ครั้ง/วัน ใช้ร่วมกันทุกคน หุ้นที่เกินจะถูกเลื่อนไปวันถัดไป
              </span>
            </dd>
          </dl>

          <ul className="mt-5 divide-y divide-line text-sm">
            {data.jobs.map((j) => (
              <li key={j.id} className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-0.5 py-2">
                <span>{JOBS[j.id] ?? j.id}</span>
                <span className="num text-right text-muted">
                  {j.last_success_utc ? when(j.last_success_utc) : "ยังไม่เคยทำงาน"}
                </span>
                {j.last_error && j.last_error_utc && (
                  <span className="w-full text-xs text-down">
                    ⚠ ล้มเหลว {formatAgo(j.last_error_utc)}: {j.last_error}
                  </span>
                )}
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}
