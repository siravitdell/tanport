import assert from "node:assert/strict";
import { describe, it } from "node:test";

import { daysSince, formatAgo, formatShortDate, formatTime } from "./dates.ts";

const NOW = new Date("2026-11-29T05:00:00Z");

describe("relative times", () => {
  const cases: Array<[string, string]> = [
    ["2026-11-29T04:59:40Z", "เมื่อสักครู่"],
    ["2026-11-29T04:45:00Z", "15 นาทีที่แล้ว"],
    ["2026-11-29T02:00:00Z", "3 ชั่วโมงที่แล้ว"],
    ["2026-11-28T05:00:01Z", "23 ชั่วโมงที่แล้ว"],
    ["2026-11-27T04:00:00Z", "2 วันที่แล้ว"],
  ];
  for (const [at, text] of cases) {
    it(`${at} → ${text}`, () => assert.equal(formatAgo(at, NOW), text));
  }

  it("daysSince", () => {
    assert.equal(daysSince("2026-11-29T00:00:00Z", NOW), 0);
    assert.equal(daysSince("2026-11-25T14:00:00Z", NOW), 3);
  });
});

describe("Bangkok display", () => {
  it("time and short date", () => {
    assert.equal(formatTime("2026-11-28T21:00:00Z"), "04:00"); // next day in Bangkok
    assert.equal(formatShortDate("2026-11-24"), "24 พ.ย.");
  });
});
