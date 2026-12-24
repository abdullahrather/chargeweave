/** One number of an overview, with a dot in the colour of what it counts. */
export function Count({ label, value, dot }: { label: string; value: number; dot: string }) {
  return (
    <div className="flex flex-col-reverse justify-end bg-surface px-5 py-4">
      <dt className="flex items-center gap-2 text-sm text-muted">
        <span aria-hidden className={`size-2 shrink-0 rounded-full ${dot}`} />
        {label}
      </dt>
      <dd className="text-3xl font-semibold tracking-tight tabular-nums">{value}</dd>
    </div>
  );
}
