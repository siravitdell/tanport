import assert from "node:assert/strict";
import { describe, it } from "node:test";

import {
  addDecimals,
  arrow,
  direction,
  divideByInt,
  formatDecimal,
  formatPct,
  formatSigned,
  formatThb,
  formatThbSigned,
  formatUsd,
  isDecimal,
  mulDecimals,
  negate,
  shiftDecimal,
} from "./format.ts";

const M = "−";

describe("formatDecimal", () => {
  const cases: Array<[string, number, string]> = [
    ["179268.4", 0, "179,268"],
    ["179268.5", 0, "179,269"],
    ["1.005", 2, "1.01"], // half-up on the digits; a float would give 1.00
    ["2.675", 2, "2.68"],
    ["-1.005", 2, `${M}1.01`], // half away from zero
    ["-0.004", 2, "0.00"], // rounds to zero: no minus
    ["0", 2, "0.00"],
    ["12.5", 4, "12.5000"],
    ["999.995", 2, "1,000.00"],
    ["1234567.891", 2, "1,234,567.89"],
    ["0.000001", 6, "0.000001"],
    ["+3", 1, "3.0"],
    ["99.5", 0, "100"],
  ];
  for (const [input, dp, expected] of cases) {
    it(`${input} @${dp} → ${expected}`, () => {
      assert.equal(formatDecimal(input, dp), expected);
    });
  }

  it("rejects non-decimal input", () => {
    for (const bad of ["", "abc", "1e5", "1.2.3", "NaN", " - 1"]) {
      assert.throws(() => formatDecimal(bad, 2), /not a decimal string/);
    }
  });
});

describe("signed formats", () => {
  const cases: Array<[string, string, string]> = [
    ["0.4012", "+0.40%", "up"],
    ["-1.38", `${M}1.38%`, "down"],
    ["0", "0.00%", "flat"],
    ["-0.001", "0.00%", "flat"],
    ["0.005", "+0.01%", "up"],
  ];
  for (const [input, pct, dir] of cases) {
    it(`${input} → ${pct} (${dir})`, () => {
      assert.equal(formatPct(input), pct);
      assert.equal(direction(input), dir);
    });
  }

  it("formatSigned", () => {
    assert.equal(formatSigned("2.444", 2), "+2.44");
    assert.equal(formatSigned("-5.4", 2), `${M}5.40`);
  });
});

describe("currency", () => {
  it("THB", () => {
    assert.equal(formatThb("179268.42"), "฿179,268");
    assert.equal(formatThb("534.5"), "฿535");
    assert.equal(formatThbSigned("714.2"), "+฿714");
    assert.equal(formatThbSigned("-2484.4"), `${M}฿2,484`);
    assert.equal(formatThbSigned("0.2"), "฿0");
  });

  it("USD", () => {
    assert.equal(formatUsd("611.7234"), "$611.72");
    assert.equal(formatUsd("28.725"), "$28.73");
  });
});

describe("exact decimal arithmetic", () => {
  it("addDecimals", () => {
    assert.equal(addDecimals(["0.1", "0.2"]), "0.3"); // 0.30000000000000004 as floats
    assert.equal(addDecimals(["534.12", "-34.120001"]), "499.999999");
    assert.equal(addDecimals(["534.12", "-34.119999"]), "500.000001");
    assert.equal(addDecimals(["-1", "0.5"]), "-0.5");
    assert.equal(addDecimals([]), "0");
    assert.equal(addDecimals(["12"]), "12");
  });

  it("mulDecimals", () => {
    assert.equal(mulDecimals("1.5", "585.40"), "878.100");
    assert.equal(mulDecimals("0.1", "0.2"), "0.02"); // 0.020000000000000004 as floats
    assert.equal(mulDecimals("-2", "3.5"), "-7.0");
    assert.equal(mulDecimals("-2", "-3"), "6");
    assert.equal(mulDecimals("0", "-3"), "0");
    // a trade: 1.5 × 585.40 + 0.9 fee, at 33.20
    assert.equal(formatDecimal(mulDecimals(addDecimals([mulDecimals("1.5", "585.40"), "0.9"]), "33.20"), 2), "29,182.80");
  });

  it("divideByInt", () => {
    assert.equal(divideByInt("5610", 12, 2), "467.50");
    assert.equal(divideByInt("100", 3, 2), "33.33");
    assert.equal(divideByInt("200", 3, 2), "66.67"); // half-up
    assert.equal(divideByInt("1", 8, 2), "0.13"); // 0.125
    assert.equal(divideByInt("6783.4", 12, 0), "565");
    assert.equal(divideByInt("-10", 4, 1), "-2.5");
    assert.equal(divideByInt("0.123456789", 1, 3), "0.123"); // more decimals than kept
    assert.throws(() => divideByInt("1", 0, 2));
  });

  it("negate and isDecimal", () => {
    assert.equal(negate("1.5"), "-1.5");
    assert.equal(negate("-1.5"), "1.5");
    assert.equal(negate("+2"), "-2");
    assert.equal(addDecimals(["10", negate("0.25")]), "9.75");
    assert.ok(isDecimal("12.5") && isDecimal(" 3 ") && isDecimal("-0.1"));
    assert.ok(!isDecimal("") && !isDecimal("1e3") && !isDecimal("1,000") && !isDecimal(".5"));
  });

  it("shiftDecimal", () => {
    assert.equal(shiftDecimal("0.15", 2), "15");
    assert.equal(shiftDecimal("0.3", 2), "30");
    assert.equal(shiftDecimal("0.125", 2), "12.5");
    assert.equal(shiftDecimal("-0.001", 2), "-0.1");
    assert.equal(formatDecimal(shiftDecimal("0.15", 2), 0), "15");
  });
});

describe("arrow", () => {
  it("never relies on color alone", () => {
    assert.equal(arrow("up"), "▲");
    assert.equal(arrow("down"), "▼");
    assert.equal(arrow("flat"), "");
  });
});
