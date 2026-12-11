import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { InstructionsView } from "./Instructions";
import { stubApi } from "./testing";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("shows the instructions, read only", async () => {
  const text = "# The UnderCover Agent\n\nYou are the UnderCover Agent.";
  stubApi({ "/api/instructions": { text } });
  render(<InstructionsView />);
  expect(
    (await screen.findByText(/You are the UnderCover Agent/)).textContent,
  ).toBe(text);
  expect(screen.queryByRole("textbox")).toBeNull();
  expect(screen.queryByRole("button")).toBeNull();
});
