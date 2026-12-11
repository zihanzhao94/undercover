import {
  cleanup,
  fireEvent,
  render,
  screen,
  within,
} from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { Queue, QUEUE_REFRESH_MS } from "./Queue";
import { stubApi, summary } from "./testing";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

const queue = [
  summary,
  {
    ...summary,
    claim_id: "CLM-1010",
    customer_name: "Stuart Price",
    claim_type: "emergency_medical",
    amount_claimed: 1350,
    status: "waiting_for_signoff" as const,
    decision: "approve" as const,
    payout: 1300,
  },
  {
    ...summary,
    claim_id: "CLM-1013",
    status: "decided" as const,
    decision: "decline" as const,
    payout: 0,
  },
  {
    ...summary,
    claim_id: "CLM-1020",
    status: "decided" as const,
    decision: "approve" as const,
    payout: 240,
    paid: true,
  },
];

it("lists the queue with where each claim stands", async () => {
  stubApi({ "/api/claims": queue });
  render(<Queue onOpen={vi.fn()} />);
  const row = (await screen.findByRole("button", { name: "CLM-1010" })).closest(
    "tr",
  );
  if (!row) throw new Error("no row");
  expect(within(row).getByText("Stuart Price")).toBeDefined();
  expect(within(row).getByText("Emergency medical")).toBeDefined();
  expect(within(row).getByText("$1,350.00")).toBeDefined();
  expect(within(row).getByText("Waiting for sign-off")).toBeDefined();
  expect(within(row).getByText("Approved")).toBeDefined();
  expect(within(row).getByText("$1,300.00")).toBeDefined();
  expect(screen.getAllByRole("row")).toHaveLength(5);
  expect(screen.getByText("Approved, paid")).toBeDefined();
  const counts = screen.getByRole("list", { name: "Claims by state" });
  expect(
    within(counts)
      .getAllByRole("listitem")
      .map((item) => item.textContent),
  ).toEqual(["1Waiting", "0In progress", "1Waiting for sign-off", "2Decided"]);
});

it("opens a claim", async () => {
  stubApi({ "/api/claims": queue });
  const onOpen = vi.fn();
  render(<Queue onOpen={onOpen} />);
  fireEvent.click(await screen.findByRole("button", { name: "CLM-1013" }));
  expect(onOpen).toHaveBeenCalledWith("CLM-1013");
});

it("refreshes the queue", async () => {
  vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
  const fetch = stubApi({ "/api/claims": queue });
  render(<Queue onOpen={vi.fn()} />);
  await screen.findByRole("button", { name: "CLM-1001" });
  vi.advanceTimersByTime(QUEUE_REFRESH_MS);
  expect(fetch).toHaveBeenCalledTimes(2);
});
