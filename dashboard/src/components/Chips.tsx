import type { DecisionKind, RunStatus, Status, TodoState } from "../api";
import { decisionLabels, runLabels, statusLabels, todoLabels } from "../format";

export function StatusChip({ status }: Readonly<{ status: Status }>) {
  return (
    <span className={`chip status-${status}`}>{statusLabels[status]}</span>
  );
}

export function TodoChip({ state }: Readonly<{ state: TodoState }>) {
  return <span className={`chip todo-${state}`}>{todoLabels[state]}</span>;
}

export function RunChip({ status }: Readonly<{ status: RunStatus }>) {
  return <span className={`chip run-${status}`}>{runLabels[status]}</span>;
}

export function DecisionChip({
  decision,
}: Readonly<{ decision: DecisionKind }>) {
  return (
    <span className={`chip decision-${decision}`}>
      {decisionLabels[decision]}
    </span>
  );
}
