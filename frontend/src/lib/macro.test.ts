import assert from "node:assert/strict";
import { describe, it } from "node:test";

import { describeMacro, macroTimeText } from "./macro.ts";

describe("macro events in Thai", () => {
  it("FOMC: 14:00 New York is 02:00 the next morning in Bangkok (winter)", () => {
    assert.deepEqual(describeMacro({ name: "FOMC", projections: true }, "2026-12-09T19:00:00Z", "2026-12-09"), {
      title: "FOMC ประกาศผลประชุมนโยบายการเงิน (ดอกเบี้ย)",
      detail: ["แถลงการณ์ 02:00 น. เช้าวันถัดไป (เวลาไทย)", "มีประมาณการเศรษฐกิจ (dot plot)"],
    });
  });

  it("CPI / NFP at 08:30 New York: same evening in Bangkok", () => {
    assert.deepEqual(describeMacro({ name: "CPI" }, "2026-12-10T13:30:00Z", "2026-12-10"), {
      title: "CPI ตัวเลขเงินเฟ้อสหรัฐฯ",
      detail: ["ประกาศ 20:30 น. (เวลาไทย)"],
    });
    assert.equal(macroTimeText("2027-07-02T12:30:00Z", "2027-07-02"), "19:30 น. (เวลาไทย)"); // summer
  });

  it("unknown kinds and missing times", () => {
    assert.deepEqual(describeMacro({ name: "GDP" }, null, "2027-01-28"), { title: "GDP", detail: [] });
    assert.deepEqual(describeMacro({}, null, "2027-01-28"), { title: "Macro", detail: [] });
    assert.equal(macroTimeText(null, "2027-01-28"), null);
  });
});