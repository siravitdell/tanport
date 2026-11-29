/** Thai wording for US macro events (pure; tested). */

import { bangkokDateOf, bangkokTimeOf } from "./earnings.ts";

export interface MacroText {
  title: string;
  detail: string[];
}

const TITLES: Record<string, string> = {
  FOMC: "FOMC ประกาศผลประชุมนโยบายการเงิน (ดอกเบี้ย)",
  CPI: "CPI ตัวเลขเงินเฟ้อสหรัฐฯ",
  NFP: "NFP ตัวเลขจ้างงานนอกภาคเกษตรสหรัฐฯ",
};

/** "20:30 น. เวลาไทย" or "02:00 น. เช้าวันถัดไป (เวลาไทย)" for an event on US date `usDate`. */
export function macroTimeText(timeUtc: string | null, usDate: string): string | null {
  if (!timeUtc) return null;
  const nextDay = bangkokDateOf(timeUtc) > usDate;
  return `${bangkokTimeOf(timeUtc)} น.${nextDay ? " เช้าวันถัดไป" : ""} (เวลาไทย)`;
}

export function describeMacro(payload: Record<string, unknown>, timeUtc: string | null, usDate: string): MacroText {
  const name = typeof payload.name === "string" ? payload.name : "Macro";
  const detail: string[] = [];
  const when = macroTimeText(timeUtc, usDate);
  if (when) detail.push(name === "FOMC" ? `แถลงการณ์ ${when}` : `ประกาศ ${when}`);
  if (name === "FOMC" && payload.projections === true) detail.push("มีประมาณการเศรษฐกิจ (dot plot)");
  return { title: TITLES[name] ?? name, detail };
}
