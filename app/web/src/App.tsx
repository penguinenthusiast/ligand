import { useCallback, useEffect, useState } from "react";
import Home from "./screens/Home";
import ScreenPage from "./screens/ScreenPage";
import Agent from "./screens/Agent";
import Shortlist from "./screens/Shortlist";
import type { Screen } from "./lib/api";

type Route = "home" | "screen" | "shortlist" | "agent";

const ROUTES: Record<string, Route> = {
  "": "home",
  "#/": "home",
  "#/screen": "screen",
  "#/shortlist": "shortlist",
  "#/agent": "agent",
};

function useHashRoute(): [Route, (next: Route) => void] {
  const read = () => ROUTES[window.location.hash] ?? "home";
  const [route, setRoute] = useState<Route>(read);
  useEffect(() => {
    const onChange = () => setRoute(read());
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);
  const go = useCallback((next: Route) => {
    window.location.hash = next === "home" ? "#/" : `#/${next}`;
  }, []);
  return [route, go];
}

export default function App() {
  const [route, go] = useHashRoute();
  // The screening result is held here so the shortlist can read it, and so the map can show the
  // compounds that landed in open water. It is never persisted: a reload starts clean.
  const [screen, setScreen] = useState<Screen | null>(null);

  useEffect(() => {
    document.title =
      route === "home"
        ? "Ligand — what it holds"
        : route === "screen"
          ? "Ligand — screening a spreadsheet"
          : route === "agent"
            ? "Ligand — the agent that lost"
            : "Ligand — the shortlist";
  }, [route]);

  // Setting the result does not navigate: the intake screen has its own thing to show, and the
  // shortlist is a step the reader takes deliberately.
  const onScreened = useCallback((result: Screen) => setScreen(result), []);

  return (
    <>
      <nav className="nav">
        <span className="nav-mark">Ligand</span>
        <span className="chip">EGFR · wild type</span>
        {screen ? (
          <span className="chip">{screen.filename}</span>
        ) : (
          <span className="chip">one assay protocol</span>
        )}
        <span className="nav-links">
          <a href="#/" aria-current={route === "home" ? "page" : undefined}>
            Chemistry
          </a>
          <a href="#/screen" aria-current={route === "screen" ? "page" : undefined}>
            Screen
          </a>
          <a href="#/shortlist" aria-current={route === "shortlist" ? "page" : undefined}>
            Shortlist
          </a>
          <a href="#/agent" aria-current={route === "agent" ? "page" : undefined}>
            The agent
          </a>
        </span>
      </nav>

      {route === "home" && <Home screen={screen} />}
      {route === "screen" && <ScreenPage screen={screen} onScreened={onScreened} go={go} />}
      {route === "shortlist" && <Shortlist screen={screen} />}
      {route === "agent" && <Agent />}
    </>
  );
}
