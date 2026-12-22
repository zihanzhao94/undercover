import type { Section, Step } from "../api";
import { sectionName } from "../format";

// The documents mark their topics in bold, like **Wild animals.**
function withBold(text: string) {
  return text
    .split("**")
    .map((part, index) =>
      index % 2 === 1 ? <strong key={index}>{part}</strong> : part,
    );
}

// The sections of the wording and the manual the agent read, each listed once
export function SectionsRead({ steps }: Readonly<{ steps: Step[] }>) {
  const sections = new Map(
    steps
      .filter((step) => step.kind === "section_read")
      .map((step) => JSON.parse(step.content) as Section)
      .map((section) => [sectionName(section), section.text]),
  );
  if (sections.size === 0) return null;

  return (
    <section className="panel" aria-labelledby="sections-title">
      <h2 id="sections-title">Sections read</h2>
      <div className="sections">
        {[...sections].map(([name, text]) => (
          <details className="section-read" key={name}>
            <summary>{name}</summary>
            <p className="section-text small">{withBold(text)}</p>
          </details>
        ))}
      </div>
    </section>
  );
}
