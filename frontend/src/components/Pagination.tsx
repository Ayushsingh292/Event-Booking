type Props = { page: number; totalPages: number; onChange: (page: number) => void };

/** Previous / "Page X of Y" / Next; renders nothing when there is only one page. */
export default function Pagination({ page, totalPages, onChange }: Props) {
  if (totalPages <= 1) return null;
  const button =
    "rounded-md border border-slate-300 px-3 py-1.5 text-sm hover:bg-slate-100 disabled:opacity-50";
  return (
    <nav aria-label="Pages" className="mt-8 flex items-center justify-center gap-4">
      <button
        type="button"
        onClick={() => onChange(page - 1)}
        disabled={page <= 1}
        className={button}
      >
        Previous
      </button>
      <span className="text-sm text-slate-600">
        Page {page} of {totalPages}
      </span>
      <button
        type="button"
        onClick={() => onChange(page + 1)}
        disabled={page >= totalPages}
        className={button}
      >
        Next
      </button>
    </nav>
  );
}
