import { STATES } from "./format";
import type { Status } from "./types";

export function StateChip({ status }: Readonly<{ status: Status }>) {
  return <span className={`chip state-${status}`}>{STATES[status]}</span>;
}
