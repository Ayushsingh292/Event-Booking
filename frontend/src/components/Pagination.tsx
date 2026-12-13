import Icon from "./Icon";

type Props = { page: number; totalPages: number; onChange: (page: number) => void };

/** Previous / "Page X of Y" / Next; renders nothing when there is only one page. */
export default function Pagination({ page, totalPages, onChange }: Props) {
  if (totalPages <= 1) return null;
  return (
    <nav aria-label="Pages" className="mt-10 flex items-center justify-center gap-3">
      <button
        type="button"
        onClick={() => onChange(page - 1)}
        disabled={page <= 1}
        className="btn-secondary"
      >
        <Icon name="chevronLeft" />
        Previous
      </button>
      <span className="rounded-xl bg-white px-4 py-2.5 text-sm font-medium text-zinc-600 ring-1 ring-zinc-200">
        Page {page} of {totalPages}
      </span>
      <button
        type="button"
        onClick={() => onChange(page + 1)}
        disabled={page >= totalPages}
        className="btn-secondary"
      >
        Next
        <Icon name="chevronRight" />
      </button>
    </nav>
  );
}
