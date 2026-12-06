# Four-page frontend integration record

**Run date:** 5 December 2026. **Environment:** Windows, headless Microsoft Edge, React production build served by FastAPI, real PostgreSQL 17.12 with 9,997 recipes. UI and API used the same local origin. Tests started with fresh per-test browser storage.

| Scenario | Browser action and observation | Evidence |
|---|---|---|
| Pantry retrieval and details | Selected Tomato, minimum protein 20 g and maximum fat 20 g. The first result was RCP00199. Opened the returned ID, confirmed tomato was owned and checked both nutrient limits against the detail response. | [HTTP exchanges](browser/flow-6.json) · [Search](screenshots/01-search.png) · [Detail](screenshots/02-detail.png) |
| Meal planning and persistence | Added 2 servings of that recipe (1,048 kcal). Changed to 3 servings (1,572 kcal) and reloaded. The selected quantity and recalculated totals were restored. | [Plan screen](screenshots/03-planner.png) · [HTTP exchanges](browser/flow-6.json) |
| Shopping and pricing | To-buy mode had four quantifiable lines plus one unresolved line. All-ingredients mode included tomato as a fifth quantifiable line. After entering a test unit price, the to-buy subtotal became USD 2.25. The complete total remained unknown. The purchased checkbox survived reload. | [Shopping screen](screenshots/04-shopping.png) · [HTTP exchanges](browser/flow-6.json) |
| Empty, missing, slow and failed requests | A zero-minute limit returned a real empty result; clearing filters restored results. An absent recipe produced a real HTTP 404. The browser test delayed and injected one HTTP 503 to exercise loading and retry. Retry then called the live API successfully. | [Failure and recovery exchanges](browser/flow-42.json) |
| Mobile and direct purchase | At 390 × 844, opened RCP00001, added it directly to the shopping list, and verified that the page fitted the viewport. Expanded search filters, submitted “chicken curry” and observed highlighted result text. | [Mobile screen](screenshots/05-mobile.png) · [HTTP exchanges](browser/flow-53.json) |

**Automated result:** all 3 browser scenarios passed. The [API verification record](api-verification.md) covers 6 business tests, 44 original HTTP checks, 3 direct SQL parity comparisons and 13 extension checks. The [browser test source](../../frontend_part_d/tests/flow.spec.ts) documents the executable assertions. Prices in the checks are controlled inputs, in USD per displayed unit.

These records measure functional integration. Participant observations and usability findings belong in the group's separate user-study materials when that study is conducted.
