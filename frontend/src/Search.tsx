import { useState, useEffect, useRef } from "react";
import { emptyQuery, searchRequest, useApi } from "./model";
import type { Query, Ingredient, Options, Page } from "./model";
import { Notice, Empty } from "./common";

export function Search({
  initialScroll,
  draft,
  setDraft,
  query,
  apply,
  offset,
  page,
}: {
  initialScroll: number;
  draft: Query;
  setDraft: (q: Query) => void;
  query: Query;
  apply: (q: Query) => void;
  offset: number;
  page: (n: number) => void;
}) {
  const [filtersOpen, showFilters] = useState(false);
  const [lookup, setLookup] = useState(""),
    [invalid, setInvalid] = useState("");
  const catalog = useApi<Ingredient[]>(
    "/ingredients" + (lookup ? "?term=" + encodeURIComponent(lookup) : ""),
  );
  const options = useApi<Options>("/filters");
  const req = searchRequest(query, offset),
    results = useApi<Page>(req.path, req.body);
  const restore = useRef(initialScroll);
  useEffect(() => {
    if (results.data && restore.current) {
      window.scrollTo(0, restore.current);
      restore.current = 0;
    }
  }, [results.data]);
  const setFilter = (k: string, v: string | boolean | string[]) => {
    const filters = { ...draft.filters };
    if (v === "" || v === false || (Array.isArray(v) && !v.length))
      delete filters[k];
    else filters[k] = v;
    setDraft({ ...draft, filters });
  };
  function run(e: React.FormEvent) {
    e.preventDefault();
    for (const key of ["calories", "protein_g", "fat_g"]) {
      const lo = draft.filters["min_" + key],
        hi = draft.filters["max_" + key];
      if (lo != null && hi != null && Number(lo) > Number(hi)) {
        setInvalid(
          "Minimum must be less than or equal to maximum for " +
            key.replace("_g", "") +
            ".",
        );
        return;
      }
    }
    setInvalid("");
    setLookup("");
    showFilters(false);
    apply({ ...draft, term: draft.term.trim() });
  }
  function clear() {
    setDraft(emptyQuery);
    apply(emptyQuery);
    setLookup("");
    setInvalid("");
  }
  const filterInput = (k: string, l: string, step = "1") => (
    <label key={k}>
      {l}
      <input
        type="number"
        min="0"
        step={step}
        placeholder="Any"
        value={String(draft.filters[k] ?? "")}
        onChange={(e) => setFilter(k, e.target.value)}
      />
    </label>
  );
  const add = (i: Ingredient) => {
    setDraft({ ...draft, pantry: [...draft.pantry, i] });
    setLookup("");
  };
  const active =
    query.pantry.length > 0 ||
    !!query.term ||
    !!Object.keys(query.filters).length;
  return (
    <>
      <header className="hero">
        <div>
          <span className="overline">Recipe search</span>
          <h1>Cook from your pantry.</h1>
          <p>Find recipes with the ingredients you have on hand.</p>
        </div>
      </header>
      <button
        className="mobilefilters"
        aria-expanded={filtersOpen}
        onClick={() => showFilters(!filtersOpen)}
      >
        {filtersOpen ? "Hide filters" : "Search & filters"}
      </button>
      <div className="searchgrid">
        <form
          className={"panel filters " + (filtersOpen ? "open" : "")}
          onSubmit={run}
        >
          <div className="paneltitle">
            <h2>Your pantry</h2>
            <button type="button" className="link" onClick={clear}>
              Reset
            </button>
          </div>
          <label>
            Find an ingredient
            <input
              type="search"
              value={lookup}
              placeholder="Tomato, paneer, garlic…"
              onChange={(e) => setLookup(e.target.value)}
            />
          </label>
          <div className="chips">
            {draft.pantry.map((i) => (
              <button
                key={i.canonical_id}
                type="button"
                className="chip selected"
                aria-label={"Remove " + i.canonical_name}
                onClick={() =>
                  setDraft({
                    ...draft,
                    pantry: draft.pantry.filter(
                      (x) => x.canonical_id !== i.canonical_id,
                    ),
                  })
                }
              >
                {i.canonical_name} ×
              </button>
            ))}
          </div>
          <Notice {...catalog} />
          <div className="choices">
            {(catalog.data || [])
              .filter(
                (i) =>
                  !draft.pantry.some((x) => x.canonical_id === i.canonical_id),
              )
              .slice(0, lookup ? 15 : 5)
              .map((i) => (
                <button
                  type="button"
                  className="chip"
                  key={i.canonical_id}
                  onClick={() => add(i)}
                >
                  + {i.canonical_name}
                </button>
              ))}
            {lookup && catalog.data?.length === 0 && (
              <small>No matching ingredients</small>
            )}
          </div>
          <hr />
          <h2>Filters</h2>
          <Notice {...options} />
          <label>
            Cuisine
            <select
              value={String(draft.filters.cuisine || "")}
              onChange={(e) => setFilter("cuisine", e.target.value)}
            >
              <option value="">All cuisines</option>
              {options.data?.cuisine.map((c) => (
                <option key={c}>{c}</option>
              ))}
            </select>
          </label>
          <div className="pair">
            {filterInput("max_total_minutes", "Max time (min)")}
            {filterInput("max_cost_usd", "Max cost ($)", "0.01")}
          </div>
          <details className="advanced">
            <summary>Nutrition & dietary filters</summary>
            {[
              ["calories", "Calories (kcal)"],
              ["protein_g", "Protein (g)"],
              ["fat_g", "Fat (g)"],
            ].map(([k, l]) => (
              <fieldset key={k}>
                <legend>{l} per serving</legend>
                <div className="pair">
                  {filterInput(
                    "min_" + k,
                    "Min " + l,
                    k === "calories" ? "1" : "0.1",
                  )}
                  {filterInput(
                    "max_" + k,
                    "Max " + l,
                    k === "calories" ? "1" : "0.1",
                  )}
                </div>
              </fieldset>
            ))}
            <fieldset>
              <legend>Dietary preferences</legend>
              {[
                ["want_vegetarian", "Vegetarian"],
                ["want_vegan", "Vegan"],
                ["want_gluten_free", "Gluten-free"],
              ].map(([k, l]) => (
                <label className="check" key={k}>
                  <input
                    type="checkbox"
                    checked={!!draft.filters[k]}
                    onChange={(e) => setFilter(k, e.target.checked)}
                  />
                  {l}
                </label>
              ))}
            </fieldset>
            <fieldset>
              <legend>Exclude allergens</legend>
              <div className="checkgrid">
                {options.data?.exclude_allergens.map((tag) => {
                  const tags = (draft.filters.exclude_allergens ||
                    []) as string[];
                  return (
                    <label className="check" key={tag}>
                      <input
                        type="checkbox"
                        checked={tags.includes(tag)}
                        onChange={(e) =>
                          setFilter(
                            "exclude_allergens",
                            e.target.checked
                              ? [...tags, tag]
                              : tags.filter((x) => x !== tag),
                          )
                        }
                      />
                      {tag.replace("_", " ")}
                    </label>
                  );
                })}
              </div>
            </fieldset>
          </details>
          <label>
            Recipe or keyword
            <input
              type="search"
              value={draft.term}
              onChange={(e) => setDraft({ ...draft, term: e.target.value })}
              placeholder="e.g. chicken curry"
            />
          </label>
          {invalid && (
            <p role="alert" className="warning">
              {invalid}
            </p>
          )}
          <button className="primary full">Find recipes</button>
        </form>
        <section>
          <div className="resultshead">
            <div>
              <span className="overline">Recipe library</span>
              <h2>{active ? "Search results" : "Explore recipes"}</h2>
            </div>
            <span className="pagecount">Page {Math.floor(offset / 8) + 1}</span>
          </div>
          <Notice {...results} />
          {results.data && !results.data.items.length && (
            <Empty title="No recipes match these choices">
              <p>Try a wider time or nutrition range.</p>
              <button onClick={clear}>Clear filters</button>
            </Empty>
          )}
          <div className="results">
            {results.data?.items.map((h) => (
              <a
                className="recipecard"
                key={h.recipe_id}
                href={"#recipe/" + h.recipe_id}
              >
                <div className="recipetop">
                  <span className="cuisine">{h.cuisine}</span>
                  <small>{h.category}</small>
                </div>
                <h3>{h.recipe_name}</h3>
                <div className="metadata">
                  <span>{h.total_time_minutes} min</span>
                  {h.calories_per_serving != null && (
                    <span>{h.calories_per_serving} kcal / serving</span>
                  )}
                </div>
                {h.headline && (
                  <p className="snippet">
                    {h.headline
                      .split(/(<b>.*?<\/b>)/gi)
                      .map((s, i) =>
                        s.toLowerCase().startsWith("<b>") ? (
                          <mark key={i}>{s.slice(3, -4)}</mark>
                        ) : (
                          s
                        ),
                      )}
                  </p>
                )}
                <div className="cardfoot">
                  {h.matched_ingredients != null ? (
                    <span>
                      {h.matched_ingredients} of {h.ingredient_count} on hand
                    </span>
                  ) : h.rating != null ? (
                    <span>★ {h.rating.toFixed(1)}</span>
                  ) : (
                    <span>Text match</span>
                  )}
                  <strong>View recipe</strong>
                </div>
              </a>
            ))}
          </div>
          {results.data && (
            <div className="pager">
              <button
                disabled={offset === 0}
                onClick={() => page(Math.max(0, offset - 8))}
              >
                Previous
              </button>
              <button
                disabled={results.data.next_offset == null}
                onClick={() => page(results.data!.next_offset!)}
              >
                Next page
              </button>
            </div>
          )}
        </section>
      </div>
    </>
  );
}
