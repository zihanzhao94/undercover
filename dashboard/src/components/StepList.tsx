import type { Section, Step } from "../api";
import { sectionName, time } from "../format";
import { Message } from "./Message";

const SUMMARY_LENGTH = 90;

export function StepList({
  steps,
  error,
}: Readonly<{ steps?: Step[]; error?: Error }>) {
  return (
    <section className="panel" aria-labelledby="steps-title">
      <h2 id="steps-title">Agent at work</h2>
      {!steps && <Message error={error} />}
      {steps?.length === 0 && (
        <p className="muted">
          No steps yet. They appear here as the agent works.
        </p>
      )}
      {steps && steps.length > 0 && (
        <ol className="steps">
          {steps.map((step) => (
            <li key={step.step_id} className={`step step-${step.kind}`}>
              <span className="step-time small muted">
                {time(step.created_at)}
              </span>
              <StepBody step={step} />
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}

function StepBody({ step }: Readonly<{ step: Step }>) {
  if (step.kind === "tool_call")
    return (
      <p>
        <span className="step-label">Called</span>{" "}
        <code className="mono">{step.content}</code>
      </p>
    );
  if (step.kind === "tool_result") {
    const summary =
      step.content.length > SUMMARY_LENGTH
        ? `${step.content.slice(0, SUMMARY_LENGTH)}...`
        : step.content;
    return (
      <details>
        <summary>
          <span className="step-label">Result</span>{" "}
          <code className="mono">{summary}</code>
        </summary>
        <pre className="step-result">{step.content}</pre>
      </details>
    );
  }
  if (step.kind === "section_read")
    return (
      <p>
        <span className="step-label">Read</span>{" "}
        {sectionName(JSON.parse(step.content) as Section)}
      </p>
    );
  return (
    <p>
      <span className="step-label">
        {step.kind === "error" ? "Failed" : "Agent"}
      </span>{" "}
      {step.content}
    </p>
  );
}
