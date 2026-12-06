import type { Nutrients } from "./model";
import { decimal } from "./model";
export function Notice({
  error,
  retry,
  loading,
}: {
  error?: string;
  retry?: () => void;
  loading?: boolean;
}) {
  if (error)
    return (
      <div className="notice error" role="alert">
        {error}{" "}
        {retry && (
          <button className="link" onClick={retry}>
            Retry
          </button>
        )}
      </div>
    );
  if (loading)
    return (
      <div className="notice" role="status">
        <span className="spinner" /> Loading…
      </div>
    );
  return null;
}
export function Empty({
  title,
  children,
}: {
  title: string;
  children?: React.ReactNode;
}) {
  return (
    <div className="empty">
      <h3>{title}</h3>
      {children}
    </div>
  );
}
export function NutrientPanel({ values }: { values: Nutrients }) {
  return (
    <dl className="metrics">
      {[
        ["calories", "Energy", "kcal"],
        ["protein_g", "Protein", "g"],
        ["fat_g", "Fat", "g"],
        ["carbohydrates_g", "Carbs", "g"],
      ].map(([k, l, u]) => (
        <div key={k}>
          <dt>{l}</dt>
          <dd>
            {decimal(values[k])} {values[k] != null && <small>{u}</small>}
          </dd>
        </div>
      ))}
    </dl>
  );
}
export function Header({
  title,
  children,
}: {
  title: string;
  children?: React.ReactNode;
}) {
  return (
    <div className="pagehead">
      <h1>{title}</h1>
      {children}
    </div>
  );
}
