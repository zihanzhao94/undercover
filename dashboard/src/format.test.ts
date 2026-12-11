import { expect, it } from "vitest";
import { date, label, money, time } from "./format";

it("formats money in US dollars", () => {
  expect(money(1250)).toBe("$1,250.00");
  expect(money(0)).toBe("$0.00");
});

it("labels codes in plain words", () => {
  expect(label("trip_delay")).toBe("Trip delay");
  expect(label("emergency_medical")).toBe("Emergency medical");
});

it("formats dates and times", () => {
  expect(date("2026-06-24")).toBe("Jun 24, 2026");
  expect(time("2026-12-11T15:56:19+00:00")).toMatch(/:56:19/);
});
