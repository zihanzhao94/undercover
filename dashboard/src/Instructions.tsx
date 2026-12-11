import { useEffect, useState } from "react";
import { api } from "./api";

export function InstructionsView() {
  const [text, setText] = useState<string | null>(null);

  useEffect(() => {
    void api.instructions().then((instructions) => {
      setText(instructions.text);
    });
  }, []);

  return (
    <section className="panel" aria-labelledby="instructions-heading">
      <h1 id="instructions-heading">The agent&apos;s instructions</h1>
      <p className="muted">
        Read only. This is the text the UnderCover Agent works from, exactly as
        the backend gives it to the agent.
      </p>
      {text === null ? (
        <p className="muted">Loading the instructions</p>
      ) : (
        <pre className="instructions">{text}</pre>
      )}
    </section>
  );
}
