"use client";

import Link from "next/link";
import { useState } from "react";

import type { ProjectionResponse } from "@/lib/api";
import { addDecimals, divideByInt, formatDecimal, formatThb, mulDecimals } from "@/lib/format";
import { useApi } from "@/lib/use-api";

const STORE_KEY = "tanport-dca-monthly";
const YEARS = [1, 5, 10] as const;
const MAX = 50_000;
const STEP = 500;

const DEFAULT_MONTHLY = 5_000;

function storedMonthly(): number {
  try {
    const raw = localStorage.getItem(STORE_KEY);
    if (raw === null || raw.trim() === "") return DEFAULT_MONTHLY; // Number(null) would be 0
    const n = Number(raw);
    return Number.isInteger(n) && n >= 0 && n <= MAX ? n : DEFAULT_MONTHLY;
  } catch {
    return DEFAULT_MONTHLY;
  }
}

/** "ถ้า DCA ต่อแบบนี้…": today's income + what the monthly DCA adds, computed exactly on decimals. */
export function DcaCard() {
  const { data, error } = useApi<ProjectionResponse>("/api/income/projection");
  const [monthly, setMonthly] = useState(storedMonthly);
  const [years, setYears] = useState<(typeof YEARS)[number]>(5);

  const change = (value: number) => {
    setMonthly(value);
    try {
      localStorage.setItem(STORE_KEY, String(value));
    } catch {
      // storage blocked: the slider still works for this visit
    }
  };

  let perYear: string | null = null;
  if (data) {
    const invested = String(monthly * 12 * years); // whole baht: safe as a number
    perYear = addDecimals([data.current_net_thb, mulDecimals(invested, data.net_yield_on_new_money)]);
  }

  return (
    <section className="rounded-2xl bg-hero p-6 text-hero-ink sm:p-7" aria-labelledby="dca-title">
      <h2 id="dca-title" className="text-xl font-bold">
        ถ้า DCA ต่อแบบนี้…
      </h2>

      <label className="mt-6 block">
        <span className="flex items-baseline justify-between text-sm text-hero-muted">
          DCA ต่อเดือน <span className="num text-lg font-semibold text-hero-ink">{formatThb(String(monthly))}</span>
        </span>
        <input
          type="range"
          min={0}
          max={MAX}
          step={STEP}
          value={monthly}
          onChange={(e) => change(Number(e.target.value))}
          className="mt-3 w-full accent-hero-accent"
          aria-valuetext={`${monthly} บาทต่อเดือน`}
        />
      </label>

      <div className="mt-5 grid grid-cols-3 gap-2" role="group" aria-label="ระยะเวลา">
        {YEARS.map((y) => (
          <button
            key={y}
            type="button"
            aria-pressed={years === y}
            onClick={() => setYears(y)}
            className={`rounded-xl border py-2.5 font-semibold ${
              years === y ? "border-hero-ink bg-hero-ink text-hero" : "border-hero-muted text-hero-ink"
            }`}
          >
            {y} ปี
          </button>
        ))}
      </div>

      <div className="mt-5 rounded-xl bg-surface-2/10 px-5 py-4 ring-1 ring-hero-muted/30">
        <p className="text-sm text-hero-muted">ปันผลสุทธิต่อปี ในอีก {years} ปี</p>
        <p className="num mt-1 text-4xl font-semibold text-hero-accent">
          {perYear ? `≈ ${formatThb(perYear)}` : error ? "–" : "…"}
        </p>
        {perYear && data && (
          <p className="mt-1 text-sm text-hero-muted">
            ≈ <span className="num">{formatThb(divideByInt(perYear, 12, 0))}</span> ต่อเดือน · ตอนนี้{" "}
            <span className="num">{formatThb(data.current_net_thb)}</span> ต่อปี
          </p>
        )}
      </div>

      {data && <Assumptions data={data} />}
      {error && <p className="mt-4 text-sm text-hero-muted">คำนวณไม่ได้ตอนนี้: {error.message}</p>}
    </section>
  );
}

function Assumptions({ data }: { data: ProjectionResponse }) {
  const split = Object.entries(data.dca_split)
    .map(([t, pct]) => `${t} ${formatDecimal(pct, 0)}`)
    .join(" / ");
  return (
    <p className="mt-4 text-xs leading-relaxed text-hero-muted">
      สมมติฐาน: มูลค่าพอร์ตตอนนี้ <span className="num">{formatThb(data.current_value_thb)}</span> · แบ่งเงิน {split} ·
      yield เฉลี่ย <span className="num">{formatDecimal(data.gross_yield_pct, 1)}%</span> ก่อนภาษี (ปันผล 12 เดือนล่าสุด ÷
      ราคาล่าสุด) · ไม่รวมการเติบโตของราคาและปันผล
      {data.unknown.length > 0 && <> · ไม่มีข้อมูลปันผลของ {data.unknown.join(", ")} จึงนับเป็น 0</>} ·{" "}
      <Link href="/settings" className="underline">
        เปลี่ยนสัดส่วน
      </Link>
    </p>
  );
}
