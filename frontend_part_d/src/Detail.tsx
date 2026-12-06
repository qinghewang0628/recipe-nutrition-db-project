import { useState } from "react";
import { useApi, decimal, money, today } from "./model";
import type { Detail as Data, Ingredient, Entry } from "./model";
import { Notice, NutrientPanel } from "./common";
export function Detail({
  id,
  pantry,
  add,
}: {
  id: string;
  pantry: Ingredient[];
  add: (where: "plan" | "basket", entry: Entry) => void;
}) {
  const params = new URLSearchParams();
  pantry.forEach((i) => params.append("pantry", i.canonical_id));
  const result = useApi<Data>(
    "/recipes/" + encodeURIComponent(id) + (params.size ? "?" + params : ""),
  );
  const [servings, setServings] = useState("2"),
    [date, setDate] = useState(today()),
    [meal, setMeal] = useState("Dinner");
  const d = result.data;
  function choose(w: "plan" | "basket") {
    if (d)
      add(w, {
        id,
        name: d.recipe.recipe_name,
        date,
        meal,
        servings: Number(servings),
      });
  }
  return (
    <>
      <a className="back" href="#search">
        ‹ Back to search
      </a>
      <Notice {...result} />
      {d && (
        <>
          <div className="pagehead detailhead">
            <span className="overline">
              {d.recipe.cuisine} · {d.recipe.category}
            </span>
            <h1>{d.recipe.recipe_name}</h1>
            <div className="metadata">
              <span>{d.recipe.total_time_minutes} min</span>
              <span>{d.recipe.difficulty}</span>
              <span>Yields {d.recipe.servings} servings</span>
            </div>
          </div>
          <div className="detailgrid">
            <div>
              <section className="panel">
                <h2>Ingredients</h2>
                <p className="muted">
                  Amounts for the full recipe ({d.recipe.servings} servings).
                </p>
                {!d.pantry && (
                  <p>
                    <a href="#search">Choose pantry ingredients</a> to see what
                    you have.
                  </p>
                )}
                {(d.pantry ? ["On hand", "Missing"] : ["All ingredients"]).map(
                  (group) => {
                    const items = d.ingredients.filter(
                      (i) =>
                        !d.pantry ||
                        (group === "On hand"
                          ? d.pantry.owned
                          : d.pantry.missing
                        ).includes(i.canonical_id),
                    );
                    return (
                      <div key={group}>
                        <h3
                          className={
                            "sectionlabel " +
                            (group === "Missing" ? "rust" : "")
                          }
                        >
                          {group} · {items.length}
                        </h3>
                        <ul className="lines">
                          {items.map((i) => (
                            <li key={i.canonical_id}>
                              <strong>{i.canonical_name}</strong>
                              <span>
                                {i.qty_is_placeholder ||
                                i.qty_canonical_value == null
                                  ? i.quantity_raw
                                  : decimal(i.qty_canonical_value) +
                                    " " +
                                    (i.qty_canonical_unit || "")}
                              </span>
                            </li>
                          ))}
                        </ul>
                      </div>
                    );
                  },
                )}
              </section>
              <section className="panel">
                <h2>Method</h2>
                <ol className="steps">
                  {d.steps.map((s) => (
                    <li key={s.step_number}>{s.step_description}</li>
                  ))}
                </ol>
              </section>
            </div>
            <aside>
              <section className="panel tinted">
                <span className="overline">Nutrition per serving</span>
                <NutrientPanel values={d.nutrition.per_serving} />
                {d.nutrition.status !== "consistent" && (
                  <p className="warning">
                    Nutrition data: {d.nutrition.status}
                  </p>
                )}
                <div className="cost">
                  <span>Full recipe estimate</span>
                  <strong>{money(d.recipe.estimated_cost_usd)}</strong>
                </div>
                <p className="muted">
                  Allergens flagged:{" "}
                  {d.allergens[0]?.allergens
                    .split("|")
                    .filter(Boolean)
                    .join(", ") || "None recorded"}
                </p>
              </section>
              <form
                className="panel"
                onSubmit={(e) => {
                  e.preventDefault();
                  choose("plan");
                }}
              >
                <h2>Plan this recipe</h2>
                <label>
                  Servings to prepare
                  <input
                    type="number"
                    required
                    min="0.001"
                    max="1000"
                    step="0.001"
                    value={servings}
                    onChange={(e) => setServings(e.target.value)}
                  />
                </label>
                <div className="pair">
                  <label>
                    Date
                    <input
                      required
                      type="date"
                      value={date}
                      onChange={(e) => setDate(e.target.value)}
                    />
                  </label>
                  <label>
                    Meal
                    <select
                      value={meal}
                      onChange={(e) => setMeal(e.target.value)}
                    >
                      {["Breakfast", "Lunch", "Dinner", "Snack"].map((x) => (
                        <option key={x}>{x}</option>
                      ))}
                    </select>
                  </label>
                </div>
                <button className="primary full">Add to meal plan</button>
                <button
                  type="button"
                  className="full"
                  onClick={(e) => {
                    if (e.currentTarget.form?.reportValidity())
                      choose("basket");
                  }}
                >
                  Add to shopping list
                </button>
              </form>
            </aside>
          </div>
        </>
      )}
    </>
  );
}
