import { useMemo, useState, type ReactNode } from 'react';
import { BarChart3, Table2 } from 'lucide-react';
import { useTheme } from '@/hooks/useTheme';

export interface ChartColors {
  series: string;
  grid: string;
  axis: string;
  surface: string;
  cursor: string;
}

function tokenColor(name: string): string {
  const value = getComputedStyle(document.documentElement).getPropertyValue(`--c-${name}`).trim();
  return value ? `rgb(${value.split(/\s+/).join(', ')})` : '#888';
}

/** Chart colours resolved from the theme tokens, so SVG attributes get real values in both themes. */
export function useChartColors(): ChartColors {
  const { theme } = useTheme();
  return useMemo(
    () => ({
      series: tokenColor('series'),
      grid: tokenColor('line'),
      axis: tokenColor('muted'),
      surface: tokenColor('surface'),
      cursor: tokenColor('surface-2'),
    }),
    // The values come from the stylesheet, which changes with the theme.
    [theme],
  );
}

interface TooltipProps {
  active?: boolean;
  label?: string | number;
  payload?: { value?: number | string }[];
  format: (value: number) => string;
  labelFormat?: (label: string) => string;
}

/** Value first and strong, then what it is. */
export function ChartTooltip({ active, label, payload, format, labelFormat }: TooltipProps) {
  if (!active || !payload?.length) return null;
  const value = Number(payload[0].value ?? 0);
  return (
    <div className="rounded-lg border border-line bg-surface px-3 py-2 text-sm shadow-lg">
      <p className="font-semibold tabular-nums text-ink">{format(value)}</p>
      <p className="text-xs text-muted">{labelFormat ? labelFormat(String(label)) : label}</p>
    </div>
  );
}

interface ChartCardProps {
  title: string;
  description?: string;
  table: ReactNode;
  children: ReactNode;
  className?: string;
  empty?: boolean;
  emptyText?: string;
}

/** A chart with a switch to the same numbers as a table. */
export function ChartCard({ title, description, table, children, className = '', empty = false, emptyText }: ChartCardProps) {
  const [asTable, setAsTable] = useState(false);
  return (
    <section className={`card p-5 ${className}`} aria-label={title}>
      <div className="flex items-start justify-between gap-3">
        <div>
          <h2 className="font-medium text-ink">{title}</h2>
          {description && <p className="mt-0.5 text-sm text-muted">{description}</p>}
        </div>
        {!empty && (
          <button
            type="button"
            className="rounded-lg border border-line p-1.5 text-muted hover:bg-surface-2 hover:text-ink"
            onClick={() => setAsTable((value) => !value)}
            aria-pressed={asTable}
            aria-label={asTable ? `Show ${title} as a chart` : `Show ${title} as a table`}
            title={asTable ? 'Show as chart' : 'Show as table'}
          >
            {asTable ? <BarChart3 size={15} aria-hidden /> : <Table2 size={15} aria-hidden />}
          </button>
        )}
      </div>
      <div className="mt-4">
        {empty ? <p className="flex h-40 items-center justify-center text-sm text-muted">{emptyText ?? 'No data yet.'}</p>
          : asTable ? <div className="max-h-64 overflow-y-auto">{table}</div> : children}
      </div>
    </section>
  );
}

export function DataTable({ head, rows }: { head: string[]; rows: (string | number)[][] }) {
  return (
    <table className="w-full text-left text-sm">
      <thead className="sticky top-0 bg-surface text-xs text-muted">
        <tr>{head.map((cell, index) => <th key={cell} className={`py-1.5 font-medium ${index ? 'text-right' : ''}`}>{cell}</th>)}</tr>
      </thead>
      <tbody className="divide-y divide-line">
        {rows.map((row, rowIndex) => (
          <tr key={`${rowIndex}-${row[0]}`}>
            {row.map((cell, index) => <td key={index} className={`py-1.5 tabular-nums ${index ? 'text-right text-ink' : 'text-muted'}`}>{cell}</td>)}
          </tr>
        ))}
      </tbody>
    </table>
  );
}
