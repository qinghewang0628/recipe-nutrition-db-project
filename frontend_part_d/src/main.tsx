import { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { emptyQuery, useSaved } from "./model";
import type { Entry, Query } from "./model";
import { Search } from "./Search";
import { Detail } from "./Detail";
import { Planner, Shopping } from "./Lists";
import "./style.css";

const route = () => location.hash.slice(1) || "search";
function App() {
  const [view, setView] = useState(route),
    [query, setQuery] = useSaved<Query>("search", emptyQuery),
    [draft, setDraft] = useState(query),
    [offset, setOffset] = useState(0);
  const [plan, setPlan] = useSaved<Entry[]>("plan", []),
    [basket, setBasket] = useSaved<Entry[]>("basket", []);
  const [status, setStatus] = useState("");
  const searchScroll = useRef(0);
  useEffect(() => {
    let prev = route();
    const go = () => {
      if (prev === "search") searchScroll.current = scrollY;
      prev = route();
      setView(prev);
      setStatus("");
      if (prev !== "search") window.setTimeout(() => scrollTo(0, 0), 0);
    };
    window.addEventListener("hashchange", go);
    return () => window.removeEventListener("hashchange", go);
  }, []);
  const section = view.startsWith("recipe/") ? "search" : view;
  const navigate = (dest: string, msg: string) => {
    location.hash = dest;
    window.setTimeout(() => setStatus(msg), 50);
  };
  function add(where: "plan" | "basket", entry: Entry) {
    const rows = where === "plan" ? plan : basket;
    if (rows.length >= 100) {
      setStatus(
        "This list holds up to 100 meal entries. Remove an entry first.",
      );
      return;
    }
    if (where === "plan") {
      setPlan([...plan, entry]);
      localStorage.setItem("pt-v1-planner-day", JSON.stringify("all"));
    } else setBasket([...basket, entry]);
    navigate(where, entry.name + " added.");
  }
  return (
    <>
      <header className="mast">
        <div className="mastinner">
          <a className="brand" href="#search">
            <span className="brandmark">P</span>Pantry Table
          </a>
          <nav aria-label="Main navigation">
            {[
              ["search", "Recipe search"],
              ["plan", "Meal planner"],
              ["basket", "Shopping list"],
            ].map(([k, n]) => (
              <a
                key={k}
                aria-current={section === k ? "page" : undefined}
                href={"#" + k}
              >
                {n}
                {k === "plan" && !!plan.length && <small>{plan.length}</small>}
                {k === "basket" && !!basket.length && (
                  <small>{basket.length}</small>
                )}
              </a>
            ))}
          </nav>
        </div>
      </header>
      <main>
        {status && (
          <div role="status" className="notice success">
            {status}
          </div>
        )}
        {view === "plan" ? (
          <Planner
            entries={plan}
            set={setPlan}
            shop={(entries) => {
              setBasket([...entries]);
              localStorage.removeItem("pt-v1-checked");
              navigate(
                "basket",
                "Shopping list generated from the selected meals.",
              );
            }}
          />
        ) : view === "basket" ? (
          <Shopping entries={basket} set={setBasket} pantry={query.pantry} />
        ) : view.startsWith("recipe/") ? (
          <Detail
            key={view}
            id={view.slice(7)}
            pantry={query.pantry}
            add={add}
          />
        ) : (
          <Search
            initialScroll={searchScroll.current}
            query={query}
            draft={draft}
            setDraft={setDraft}
            apply={(q) => {
              setOffset(0);
              setQuery(q);
            }}
            offset={offset}
            page={(n) => {
              setOffset(n);
              document
                .querySelector(".resultshead")
                ?.scrollIntoView({ block: "start" });
            }}
          />
        )}
      </main>
      <footer>
        <b>Pantry Table</b>
        <span>DSC5003 · Smart Recipe and Nutrition Retrieval System</span>
      </footer>
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
