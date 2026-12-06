import { useEffect, useState } from "react";

export type Ingredient = { canonical_id: string; canonical_name: string };
export type Hit = {
  recipe_id: string;
  recipe_name: string;
  cuisine: string;
  category: string;
  total_time_minutes: number;
  calories_per_serving?: number;
  rating?: number;
  matched_ingredients?: number;
  ingredient_count?: number;
  headline?: string;
};
export type Page = { items: Hit[]; next_offset: number | null };
export type Options = {
  cuisine: string[];
  exclude_allergens: string[];
  difficulty: string[];
};
export type Nutrients = Record<string, number | null>;
export type Detail = {
  recipe: Hit & {
    servings: number;
    estimated_cost_usd: number;
    spice_level: string;
    difficulty: string;
    is_halal: boolean;
    is_halal_verifiable: boolean;
    is_vegetarian: boolean;
    is_vegan: boolean;
    is_gluten_free: boolean;
  };
  ingredients: (Ingredient & {
    qty_canonical_value: number | null;
    qty_canonical_unit: string | null;
    quantity_raw: string;
    qty_is_placeholder: boolean;
  })[];
  steps: { step_number: number; step_description: string }[];
  nutrition: { per_serving: Nutrients; status: string };
  pantry: { owned: string[]; missing: string[] } | null;
  allergens: { allergens: string }[];
};
export type Entry = {
  id: string;
  name: string;
  servings: number;
  date: string;
  meal: string;
};
export type Line = {
  canonical_id: string;
  name: string;
  unit: string;
  quantity: number;
  cost_usd: number | null;
};
export type Basket = {
  items: Line[];
  unresolved: {
    recipe_id: string;
    canonical_id: string;
    name: string;
    raw: string;
  }[];
  cost_complete: boolean;
  priced_subtotal_usd: number | null;
  total_cost_usd: number | null;
};
export type Meal = {
  requested_servings: number;
  nutrition_totals: Nutrients;
  estimated_recipe_cost_usd: number | null;
  issues: unknown[];
};
export type Criteria = Record<string, string | number | boolean | string[]>;
export type Query = { pantry: Ingredient[]; term: string; filters: Criteria };
export const emptyQuery: Query = { pantry: [], term: "", filters: {} };
export const decimal = (n: number | null | undefined) =>
  n == null
    ? "Unavailable"
    : n.toLocaleString("en-US", { maximumFractionDigits: 3 });
export const money = (n: number | null | undefined) =>
  n == null
    ? "Unknown"
    : new Intl.NumberFormat("en-US", {
        style: "currency",
        currency: "USD",
      }).format(n);
export function today() {
  const d = new Date();
  return [
    d.getFullYear(),
    String(d.getMonth() + 1).padStart(2, "0"),
    String(d.getDate()).padStart(2, "0"),
  ].join("-");
}
export function useSaved<T>(key: string, initial: T) {
  const [value, set] = useState<T>(() => {
    try {
      return (
        JSON.parse(localStorage.getItem("pt-v1-" + key) || "null") ?? initial
      );
    } catch {
      return initial;
    }
  });
  useEffect(() => {
    try {
      localStorage.setItem("pt-v1-" + key, JSON.stringify(value));
    } catch {
      /* In-memory state stays usable. */
    }
  }, [key, value]);
  return [value, set] as const;
}
export function useApi<T>(path: string | null, body?: unknown) {
  const json = body === undefined ? undefined : JSON.stringify(body);
  const [attempt, retry] = useState(0);
  const key = JSON.stringify([path, json, attempt]);
  const [result, set] = useState<{ key: string; data?: T; error?: string }>();
  useEffect(() => {
    if (!path) return;
    const controller = new AbortController();
    const base = import.meta.env.DEV ? "/api" : "";
    (async () => {
      const res = await fetch(base + path, {
        method: json === undefined ? "GET" : "POST",
        headers:
          json === undefined ? {} : { "Content-Type": "application/json" },
        body: json,
        signal: controller.signal,
      });
      if (!res.ok)
        throw Error(
          res.status === 404
            ? "This recipe could not be found."
            : res.status === 422
              ? "Check the values you entered."
              : "The recipe service is unavailable (" + res.status + ").",
        );
      const data: T = await res.json();
      if (!controller.signal.aborted) set({ key, data });
    })().catch((e) => {
      if (!controller.signal.aborted)
        set({ key, error: String(e.message || e) });
    });
    return () => controller.abort();
  }, [path, json, key]);
  const current = result?.key === key ? result : undefined;
  return {
    data: current?.data,
    error: current?.error,
    loading: !!path && !current,
    retry: () => retry((n) => n + 1),
  };
}
export function searchRequest(q: Query, offset: number) {
  const paging = { limit: 8, offset };
  if (q.pantry.length)
    return {
      path: "/browse",
      body: {
        search: { wanted: q.pantry.map((i) => i.canonical_name), ...paging },
        filters: q.filters,
        ...(q.term ? { within_ingredients_text: q.term } : {}),
      },
    };
  if (q.term)
    return {
      path: "/browse",
      body: { search: { user_query: q.term, ...paging }, filters: q.filters },
    };
  return { path: "/search/filter", body: { ...q.filters, ...paging } };
}
export function portionItems(entries: Entry[]) {
  return entries.map((e) => ({ recipe_id: e.id, servings: e.servings }));
}
