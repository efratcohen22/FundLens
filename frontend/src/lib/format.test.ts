import { asDay, asQuarter, byUnit, short } from "./format";

test("figures follow their unit", () => {
  expect(byUnit(3395628, "eur")).toBe("€3,395,628");
  expect(byUnit(54.2, "eur2")).toBe("€54.20");
  expect(byUnit(0.8480492, "percent")).toBe("84.8%");
  expect(byUnit(55419, "count")).toBe("55,419");
  expect(byUnit(0, "eur")).toBe("€0");
});

test("a missing value is N/A and never zero", () => {
  expect(byUnit(null, "percent")).toBe("N/A");
  expect(byUnit(undefined, "eur")).toBe("N/A");
});

test("axis labels are short", () => {
  expect(short(340000, "eur")).toBe("€340k");
  expect(short(1500000, "count")).toBe("1.5M");
  expect(short(0.5, "percent")).toBe("50%");
});

test("dates do not move with the reader's time zone", () => {
  expect(asDay("2018-03-01")).toBe("Mar 1, 2018");
  expect(asQuarter("2018-10-01")).toBe("2018 Q4");
});
