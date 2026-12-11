import { useState } from "react";
import { ClaimView } from "./Claim";
import { InstructionsView } from "./Instructions";
import { Queue } from "./Queue";

type View =
  | { name: "queue" }
  | { name: "claim"; claimId: string }
  | { name: "instructions" };

function Body({
  view,
  setView,
}: Readonly<{ view: View; setView: (view: View) => void }>) {
  if (view.name === "instructions") return <InstructionsView />;
  if (view.name === "claim") {
    return (
      <ClaimView
        claimId={view.claimId}
        onBack={() => {
          setView({ name: "queue" });
        }}
      />
    );
  }
  return (
    <Queue
      onOpen={(claimId) => {
        setView({ name: "claim", claimId });
      }}
    />
  );
}

export function App() {
  const [view, setView] = useState<View>({ name: "queue" });
  const onInstructions = view.name === "instructions";

  return (
    <div className="app">
      <header className="masthead">
        <p className="brand">
          <span className="wordmark">UnderCover</span>
          <span className="tagline">Claims desk</span>
        </p>
        <nav aria-label="Main">
          <button
            type="button"
            className="nav"
            aria-current={onInstructions ? undefined : "page"}
            onClick={() => {
              setView({ name: "queue" });
            }}
          >
            Queue
          </button>
          <button
            type="button"
            className="nav"
            aria-current={onInstructions ? "page" : undefined}
            onClick={() => {
              setView({ name: "instructions" });
            }}
          >
            Agent instructions
          </button>
        </nav>
      </header>
      <main>
        <Body view={view} setView={setView} />
      </main>
    </div>
  );
}
