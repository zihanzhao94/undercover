import { Link } from "react-router";
import { api, type Run } from "../api";
import { time } from "../format";
import { REFRESH_MS, useLoad } from "../useLoad";
import { RunChip, TodoChip } from "./Chips";
import { Message } from "./Message";

export function RunPanel() {
  const { data: run, error } = useLoad(api.getLatestRun, REFRESH_MS);

  return (
    <section className="panel run" aria-label="Agent's run">
      {run && <RunDetails run={run} />}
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

function RunDetails({ run }: Readonly<{ run: Run }>) {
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
          <li className="todo" key={todo.claim_id}>
            <span className="small muted">{index + 1}</span>
            <Link className="mono" to={`/claims/${todo.claim_id}`}>
              {todo.claim_id}
            </Link>
            <span className="small">{todo.note}</span>
            <TodoChip state={todo.state} />
          </li>
        ))}
      </ol>
      {run.summary && <p className="run-summary">{run.summary}</p>}
    </>
  );
}
