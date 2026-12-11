import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { App } from "./App";
import { claim, claimRoutes, stubApi, summary } from "./testing";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("opens a claim from the queue and goes back", async () => {
  stubApi({ "/api/claims": [summary], ...claimRoutes(claim) });
  render(<App />);
  fireEvent.click(await screen.findByRole("button", { name: "CLM-1001" }));
  expect(await screen.findByText(claim.story)).toBeDefined();
  fireEvent.click(screen.getByRole("button", { name: "Back to the queue" }));
  expect(
    await screen.findByRole("heading", { name: "Claims queue" }),
  ).toBeDefined();
});

it("shows the agent's instructions", async () => {
  stubApi({
    "/api/claims": [summary],
    "/api/instructions": { text: "You are the UnderCover Agent." },
  });
  render(<App />);
  fireEvent.click(screen.getByRole("button", { name: "Agent instructions" }));
  expect(
    await screen.findByText("You are the UnderCover Agent."),
  ).toBeDefined();
  expect(
    screen
      .getByRole("button", { name: "Agent instructions" })
      .getAttribute("aria-current"),
  ).toBe("page");
  fireEvent.click(screen.getByRole("button", { name: "Queue" }));
  expect(
    await screen.findByRole("heading", { name: "Claims queue" }),
  ).toBeDefined();
});
