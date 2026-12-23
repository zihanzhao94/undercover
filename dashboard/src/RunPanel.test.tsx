import { act, cleanup, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, expect, it, vi } from "vitest";
import { App } from "./App";
import type { ClaimSummary, Run } from "./api";
import { Refusal, stubApi, summary } from "./testing";

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

const running: Run = {
  run_id: 1,
  claim_cap: 5,
  status: "running",
  started_at: "2026-12-22T04:14:21+00:00",
  finished_at: null,
  summary: null,
  todos: [
    { claim_id: "CLM-1004", note: "Waiting longest", state: "done" },
    { claim_id: "CLM-1002", note: "Lost suitcase", state: "left_for_handler" },
    { claim_id: "CLM-1003", note: "Medical", state: "in_progress" },
    { claim_id: "CLM-1001", note: "Short delay", state: "to_do" },
  ],
};

const claims: ClaimSummary[] = [
  { ...summary, claim_id: "CLM-1001" },
  { ...summary, status: "left_for_handler" },
  { ...summary, claim_id: "CLM-1003", status: "decided", decision: "decline" },
  {
    ...summary,
    claim_id: "CLM-1004",
    customer_name: "Maya Patel",
    claim_type: "trip_delay",
    summary: "Flight home canceled",
    amount_claimed: 500,
    status: "decided",
    decision: "approve",
    payout: 420,
    paid: true,
  },
];

async function showQueue(run: unknown) {
  const routes: Record<string, unknown> = {
    "GET /api/claims": claims,
    "GET /api/runs/latest": run,
  };
  stubApi(routes);
  render(
    <MemoryRouter>
      <App />
    </MemoryRouter>,
  );
  const panel = await screen.findByRole("region", { name: "Agent's run" });
  return { routes, panel: within(panel) };
}

it("says when there has been no run", async () => {
  const { panel } = await showQueue(null);
  expect(await panel.findByText(/No runs yet/)).toBeDefined();
});

it("shows an error when the run can't load", async () => {
  const { panel } = await showQueue(new Refusal(500, "Server error"));
  expect((await panel.findByRole("alert")).textContent).toBe("Server error");
});

it("shows the list in the agent's order, with the state of each claim", async () => {
  const { panel } = await showQueue(running);
  expect(
    await panel.findByRole("heading", { name: "Current run" }),
  ).toBeDefined();
  expect(panel.getByText("Running")).toBeDefined();
  expect(panel.getByText("1 of 4 done")).toBeDefined();
  expect(panel.getByText(/for at most 5 claims/)).toBeDefined();
  const rows = panel.getAllByRole("listitem");
  const expected = [
    ["CLM-1004", "Waiting longest", "Done"],
    ["CLM-1002", "Lost suitcase", "Left for a handler"],
    ["CLM-1003", "Medical", "In progress"],
    ["CLM-1001", "Short delay", "To do"],
  ];
  expect(rows).toHaveLength(expected.length);
  expected.forEach((texts, index) => {
    for (const text of texts)
      expect(within(rows[index]).getByText(text)).toBeDefined();
  });
  const link = panel.getByRole("link", { name: "CLM-1004" });
  expect(link.getAttribute("href")).toBe("/claims/CLM-1004");
});

it("shows who each claim is from, what it's for and how it was decided", async () => {
  const { panel } = await showQueue(running);
  const [approved, , declined, waiting] = await panel.findAllByRole("listitem");
  expect(approved.textContent).toBe(
    "1CLM-1004Maya Patel, Trip delayFlight home canceledWaiting longest" +
      "Claimed $500.00Approved $420.00Done",
  );
  expect(within(declined).getByText("Declined")).toBeDefined();
  expect(waiting.textContent).toBe(
    "4CLM-1001Tom Becker, BaggageSuitcase lost on a connecting flight" +
      "Short delayClaimed $1,150.00To do",
  );
});

it("follows a run from its plan to its summary", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  const { routes, panel } = await showQueue({
    ...running,
    claim_cap: null,
    todos: [],
  });
  expect(
    await panel.findByText("The agent is planning its work."),
  ).toBeDefined();
  expect(panel.queryByText(/for at most/)).toBeNull();

  routes["GET /api/runs/latest"] = running;
  await act(() => vi.advanceTimersByTimeAsync(2000));
  expect(panel.getByText("1 of 4 done")).toBeDefined();

  routes["GET /api/runs/latest"] = {
    ...running,
    status: "completed",
    finished_at: "2026-12-22T04:20:00+00:00",
    summary: "Four claims worked.",
    todos: running.todos.map((todo) => ({ ...todo, state: "done" })),
  };
  await act(() => vi.advanceTimersByTimeAsync(2000));
  expect(panel.getByRole("heading", { name: "Latest run" })).toBeDefined();
  expect(panel.getByText("Completed")).toBeDefined();
  expect(panel.getByText("4 of 4 done")).toBeDefined();
  expect(panel.getByText("Four claims worked.")).toBeDefined();
});

it("shows why a run is incomplete and the claims it missed", async () => {
  const { panel } = await showQueue({
    ...running,
    status: "incomplete",
    summary: "The run stopped early. Timed out\nStill waiting: CLM-1001.",
  });
  expect(await panel.findByText("Incomplete")).toBeDefined();
  const text = panel.getByText(/The run stopped early/).textContent;
  expect(text).toContain("Still waiting: CLM-1001.");
});
