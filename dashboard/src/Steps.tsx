import { time } from "./format";
import type { Step } from "./types";

export function Steps({ steps }: Readonly<{ steps: Step[] }>) {
  return (
    <section className="panel" aria-labelledby="steps-heading">
      <h2 id="steps-heading">The agent&apos;s steps</h2>
      {steps.length === 0 ? (
        <p className="muted">No steps yet.</p>
      ) : (
        <ol className="steps" aria-live="polite">
          {steps.map((step) => (
            <li key={step.number}>
              <span className="mono muted">{time(step.at)}</span>
              <span>{step.detail}</span>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
