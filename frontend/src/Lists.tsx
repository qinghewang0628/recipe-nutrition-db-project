import { useState } from "react";
import { useApi, decimal, money, portionItems, useSaved, today } from "./model";
import type { Entry, Meal, Ingredient, Basket } from "./model";
import { Header, NutrientPanel, Notice, Empty } from "./common";
type EntriesProps = { entries: Entry[]; set: (items: Entry[]) => void };
function Amount({ v, save }: { v: number; save: (n: number) => void }) {
  const [val, edit] = useState(String(v));
  return (
    <label>
      Servings
      <input
        type="number"
        required
        min="0.001"
        step="0.001"
        max="1000"
        value={val}
        onChange={(e) => edit(e.target.value)}
        onBlur={(e) => {
          if (e.target.checkValidity()) {
            save(Number(val));
          } else {
            edit(String(v));
            e.target.reportValidity();
          }
        }}
      />
    </label>
  );
}
export function Planner({
  entries,
  set,
  shop,
}: {
  entries: Entry[];
  set: (e: Entry[]) => void;
  shop: (e: Entry[]) => void;
}) {
  const [day, daySet] = useSaved("planner-day", "all");
  const filtered = entries.filter((e) => day === "all" || day === e.date);
  const result = useApi<Meal>(filtered.length ? "/meal-plan" : null, {
    items: portionItems(filtered),
  });
  const days = [...new Set(entries.map((x) => x.date))].sort();
  return (
    <>
      <Header title="Meal planner">
        <p>Schedule recipes and adjust the portions for your table.</p>
      </Header>
      <div className="detailgrid">
        <section className="panel">
          <div className="paneltitle">
            <h2>Planned meals</h2>
            <label className="inline">
              View date
              <select value={day} onChange={(e) => daySet(e.target.value)}>
                <option value="all">All dates</option>
                {[...new Set([...days, ...(day === "all" ? [] : [day])])]
                  .sort()
                  .map((d) => (
                    <option key={d}>{d}</option>
                  ))}
              </select>
            </label>
          </div>
          {filtered.length === 0 && (
            <Empty title="No meals in this view">
              <a href="#search">Find a recipe</a>
            </Empty>
          )}
          {days
            .filter((d) => day === "all" || d === day)
            .map((d) => (
              <div key={d}>
                <h3 className="sectionlabel">{d}</h3>
                {entries.map(
                  (e, i) =>
                    e.date === d && (
                      <div className="planrow" key={e.id + e.meal + i}>
                        <div>
                          <small>{e.meal}</small>
                          <h3>
                            <a href={"#recipe/" + e.id}>{e.name}</a>
                          </h3>
                        </div>
                        <Amount
                          key={e.servings}
                          v={e.servings}
                          save={(n) =>
                            set(
                              entries.map((x, j) =>
                                j === i ? { ...x, servings: n } : x,
                              ),
                            )
                          }
                        />
                        <button
                          className="link danger"
                          aria-label={"Remove " + e.name}
                          onClick={() => set(entries.filter((_, j) => i !== j))}
                        >
                          Remove
                        </button>
                      </div>
                    ),
                )}
              </div>
            ))}
        </section>
        <aside className="panel tinted">
          <span className="overline">Selected meals</span>
          <h2>Plan totals</h2>
          <Notice {...result} />
          {result.data && (
            <>
              <p>{decimal(result.data.requested_servings)} servings planned</p>
              <NutrientPanel values={result.data.nutrition_totals} />
              <div className="cost">
                <span>Estimated recipe cost</span>
                <strong>{money(result.data.estimated_recipe_cost_usd)}</strong>
              </div>
              {result.data.issues.length > 0 && (
                <p>Some nutrient values are unavailable.</p>
              )}
            </>
          )}
          <button
            className="primary full"
            disabled={!filtered.length}
            onClick={() => shop(filtered)}
          >
            Generate shopping list
          </button>
          <small className="listnote">
            Replaces the current shopping list with these meals.
          </small>
        </aside>
      </div>
    </>
  );
}
type Prices = Record<string, number>;
function PriceInput({
  amount,
  commit,
  label,
}: {
  amount: number | undefined;
  commit: (n: number | null) => void;
  label: string;
}) {
  const [val, edit] = useState(amount == null ? "" : String(amount));
  return (
    <label className="unitprice">
      {label}
      <input
        type="number"
        min="0"
        max="99999999"
        step="0.0001"
        placeholder="Unknown"
        value={val}
        onChange={(e) => edit(e.target.value)}
        onBlur={(e) => {
          if (e.target.checkValidity()) commit(val === "" ? null : Number(val));
          else {
            e.target.reportValidity();
            edit(amount == null ? "" : String(amount));
          }
        }}
      />
    </label>
  );
}
export function Shopping({
  entries,
  set,
  pantry,
}: { pantry: Ingredient[] } & EntriesProps) {
  const [mode, setMode] = useState("To buy"),
    [prices, setPrices] = useSaved<Prices>("prices", {}),
    [checked, setChecked] = useSaved<Record<string, boolean>>("checked", {});
  const owned = new Set(pantry.map((i) => i.canonical_id));
  const unitPrices = Object.entries(prices).map(([key, usd_per_unit]) => {
    const [canonical_id, unit] = key.split("|");
    return { canonical_id, unit, usd_per_unit };
  });
  const result = useApi<Basket>(entries.length ? "/shopping-list" : null, {
    items: portionItems(entries),
    prices: unitPrices,
    pantry: mode === "To buy" ? [...owned] : [],
  });
  function price(key: string, n: number | null) {
    const next = { ...prices };
    if (n == null) delete next[key];
    else next[key] = n;
    setPrices(next);
  }
  function tick(k: string, label: string) {
    return (
      <input
        aria-label={"Mark " + label + " purchased"}
        type="checkbox"
        checked={!!checked[k]}
        onChange={(e) => setChecked({ ...checked, [k]: e.target.checked })}
      />
    );
  }
  const b = result.data;
  return (
    <>
      <Header title="Shopping list">
        <p>Combine recipe quantities and price the ingredients you need.</p>
      </Header>
      {!entries.length ? (
        <Empty title="Your shopping list is empty">
          <a href="#search">Choose recipes</a> or{" "}
          <a href="#plan">open your meal plan</a>.
        </Empty>
      ) : (
        <div className="detailgrid">
          <section className="panel">
            <div className="paneltitle">
              <h2>Ingredients</h2>
              <div className="tabs">
                {["To buy", "All ingredients"].map((t) => (
                  <button
                    key={t}
                    className={mode === t ? "on" : ""}
                    aria-pressed={mode === t}
                    onClick={() => setMode(t)}
                  >
                    {t}
                  </button>
                ))}
              </div>
            </div>
            <Notice {...result} />
            {b && (
              <>
                {!b.items.length && !b.unresolved.length && (
                  <Empty title="You have all the ingredients" />
                )}
                {b.items.map((i) => {
                  const k = i.canonical_id + "|" + i.unit;
                  return (
                    <div className="shoprow" key={k}>
                      {tick(k, i.name)}
                      <div>
                        <strong>{i.name}</strong>
                        <small>
                          {decimal(i.quantity)} {i.unit}
                          {owned.has(i.canonical_id) ? " · On hand" : ""}
                        </small>
                      </div>
                      <PriceInput
                        key={k + "-" + prices[k]}
                        amount={prices[k]}
                        label={"USD / " + i.unit}
                        commit={(n) => price(k, n)}
                      />
                      <strong>{money(i.cost_usd)}</strong>
                    </div>
                  );
                })}
                {b.unresolved.length > 0 && (
                  <>
                    <h3 className="sectionlabel">Amounts to confirm</h3>
                    {b.unresolved.map((i) => {
                      const k = i.recipe_id + "|" + i.canonical_id;
                      return (
                        <div className="unknown" key={k}>
                          {tick(k, i.name)}
                          <strong>{i.name}</strong>
                          <span>
                            {i.raw} · {i.recipe_id}
                          </span>
                        </div>
                      );
                    })}
                  </>
                )}
              </>
            )}
          </section>
          <aside>
            <section className="panel tinted">
              <span className="overline">
                {mode === "To buy" ? "To-buy cost" : "All ingredient costs"}
              </span>
              <h2>{b?.cost_complete ? "Basket total" : "Priced subtotal"}</h2>
              <p className="bigmoney">
                {b
                  ? money(
                      b.cost_complete
                        ? b.total_cost_usd
                        : b.priced_subtotal_usd,
                    )
                  : "—"}
              </p>
              {b && (
                <p>
                  {b.items.filter((i) => i.cost_usd != null).length} of{" "}
                  {b.items.length + b.unresolved.length} lines priced.{" "}
                  {b.cost_complete
                    ? ""
                    : "Full cost is pending quantities or prices."}
                </p>
              )}
            </section>
            <section className="panel">
              <h2>Recipes in this list</h2>
              {entries.map((e, i) => (
                <div className="basketrecipe" key={e.id + i}>
                  <a href={"#recipe/" + e.id}>{e.name}</a>
                  <small>{e.servings} servings</small>
                  <button
                    className="link"
                    onClick={() => set(entries.filter((_, j) => j !== i))}
                  >
                    Remove
                  </button>
                </div>
              ))}
            </section>
          </aside>
        </div>
      )}
    </>
  );
}
