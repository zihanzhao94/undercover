import { useState } from "react";
import { ClaimView } from "./Claim";
import { Queue } from "./Queue";

type View = { name: "queue" } | { name: "claim"; claimId: string };

export function App() {
  const [view, setView] = useState<View>({ name: "queue" });
  const showQueue = () => {
    setView({ name: "queue" });
  };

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
            aria-current="page"
            onClick={showQueue}
          >
            Queue
          </button>
        </nav>
      </header>
      <main>
        {view.name === "queue" ? (
          <Queue
            onOpen={(claimId) => {
              setView({ name: "claim", claimId });
            }}
          />
        ) : (
          <ClaimView claimId={view.claimId} onBack={showQueue} />
        )}
      </main>
    </div>
  );
}
