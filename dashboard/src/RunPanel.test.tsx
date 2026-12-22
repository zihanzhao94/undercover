import { act, cleanup, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, expect, it, vi } from "vitest";
import { App } from "./App";
import type { Run } from "./api";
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

async function showQueue(run: unknown) {
  const routes: Record<string, unknown> = {
    "GET /api/claims": [summary],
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
  expect(panel.getAllByRole("listitem").map((i) => i.textContent)).toEqual([
    "1CLM-1004Waiting longestDone",
    "2CLM-1002Lost suitcaseLeft for a handler",
    "3CLM-1003MedicalIn progress",
    "4CLM-1001Short delayTo do",
  ]);
  const link = panel.getByRole("link", { name: "CLM-1004" });
  expect(link.getAttribute("href")).toBe("/claims/CLM-1004");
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
