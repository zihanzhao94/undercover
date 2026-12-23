import { Link } from "react-router";
import { api, type ClaimSummary, type Run, type Todo } from "../api";
import { label, money, time } from "../format";
import { REFRESH_MS, useLoad } from "../useLoad";
import { DecisionChip, RunChip, TodoChip } from "./Chips";
import { Message } from "./Message";

export function RunPanel({ claims }: Readonly<{ claims: ClaimSummary[] }>) {
  const { data: run, error } = useLoad(api.getLatestRun, REFRESH_MS);

  return (
    <section className="panel run" aria-label="Agent's run">
      {run && <RunDetails run={run} claims={claims} />}
      {run === null && (
        <p className="muted">
          No runs yet. The agent's to-do list appears here when it runs the
          queue.
        </p>
      )}
      {run === undefined && <Message error={error} />}
    </section>
  );
}

function RunDetails({
  run,
  claims,
}: Readonly<{ run: Run; claims: ClaimSummary[] }>) {
  const { claim_cap: cap, todos } = run;
  const done = todos.filter((todo) => todo.state === "done").length;

  return (
    <>
      <div className="run-heading">
        <h2>{run.status === "running" ? "Current run" : "Latest run"}</h2>
        <RunChip status={run.status} />
        {todos.length > 0 && (
          <span className="run-progress">
            {done} of {todos.length} done
          </span>
        )}
        <span className="small muted">
          Started at {time(run.started_at)}
          {cap !== null && `, for at most ${String(cap)} claims`}
        </span>
      </div>
      {todos.length === 0 && run.status === "running" && (
        <p className="muted">The agent is planning its work.</p>
      )}
      <ol className="todos">
        {todos.map((todo, index) => (
          <TodoRow
            key={todo.claim_id}
            position={index + 1}
            todo={todo}
            claim={claims.find((claim) => claim.claim_id === todo.claim_id)}
          />
        ))}
      </ol>
      {run.summary && <p className="run-summary">{run.summary}</p>}
    </>
  );
}

function TodoRow({
  position,
  todo,
  claim,
}: Readonly<{ position: number; todo: Todo; claim?: ClaimSummary }>) {
  return (
    <li className="todo">
      <span className="small muted">{position}</span>
      <Link className="mono" to={`/claims/${todo.claim_id}`}>
        {todo.claim_id}
      </Link>
      <div className="todo-about">
        {claim && (
          <>
            {claim.customer_name}, {label(claim.claim_type)}
            <div className="small muted">{claim.summary}</div>
          </>
        )}
      </div>
      <span className="todo-note small muted">{todo.note}</span>
      <span className="todo-claimed small">
        {claim && `Claimed ${money(claim.amount_claimed)}`}
      </span>
      <span className="todo-result small">
        {claim?.decision && <DecisionChip decision={claim.decision} />}
        {claim?.decision === "approve" &&
          claim.payout !== null &&
          ` ${money(claim.payout)}`}
      </span>
      <TodoChip state={todo.state} />
    </li>
  );
}
