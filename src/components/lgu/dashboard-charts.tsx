"use client";

import { Dialog } from "@base-ui/react/dialog";
import { BarChart3, X } from "lucide-react";
import type { ElementType } from "react";
import { useEffect, useRef, useState } from "react";

import { INK, PALETTE, gradient, tint } from "@/components/admin/palette";

import { SlidePager } from "@/components/shared/slide-pager";
import { formatDisplayDate, formatShortDate } from "@/components/ui/date-picker";
import { cn } from "@/lib/utils";

/**
 * Charts for the LGU dashboard, drawn as plain HTML and SVG like the rest of
 * the app's charts rather than through a chart library.
 *
 * Every chart here is a bar chart on purpose. The risk levels use the app's
 * red / amber / green status colours, and amber against green is nearly
 * indistinguishable to a colour-blind reader — as touching pie slices they
 * would have to be told apart by colour alone. As labelled bars, each row
 * names itself (with an icon) and the colour only reinforces it.
 */

export type BarRow = {
  key: string;
  label: string;
  value: number;
  /** A CSS colour, usually a theme token such as `var(--risk-high)`. */
  color: string;
  icon?: ElementType;
  /** Shown before the label in place of an icon — a crop's emoji. */
  emoji?: string;
};

/**
 * How many crops a crop list shows at a time on the LGU screens. The rest
 * are a slide away, so a card stays one size however many crops a farm grows.
 */
export const CROP_PAGE_SIZE = 5;

/**
 * Horizontal bars sharing one scale, each with its label and value always
 * visible, so the chart doubles as its own table.
 *
 * With `pageSize`, a long chart shows that many rows at a time and slides to
 * the next ones, using the same pager as the Farmer screens. The scale and
 * the percentages still cover every row, not just the ones showing.
 */
export function HorizontalBars({
  rows,
  unit,
  unitPlural,
  label,
  onSelect,
  selectedKey,
  onHoverKey,
  pageSize,
}: {
  rows: BarRow[];
  /** Singular noun for the tooltip, e.g. "plant". */
  unit: string;
  /** Plural of `unit` where adding "s" is wrong, e.g. a translated noun. */
  unitPlural?: string;
  /** Accessible name for the whole chart. */
  label: string;
  /** Makes each row a toggle button, e.g. to filter a list by that row. */
  onSelect?: (key: string) => void;
  /** The row currently selected through `onSelect`, if any. */
  selectedKey?: string | null;
  /** Called with a row key as the pointer or focus enters it, null as it leaves. */
  onHoverKey?: (key: string | null) => void;
  /** Show this many rows at a time, with slide navigation to the rest. */
  pageSize?: number;
}) {
  const [active, setActive] = useState<string | null>(null);
  const total = rows.reduce((sum, row) => sum + row.value, 0);
  // Never divide by zero; an all-zero chart keeps its labels and empty tracks.
  const max = Math.max(...rows.map((row) => row.value), 1);

  // `as` is the element that carries a plain (non-button) row: the `<li>`
  // itself in the full list, a `<div>` inside the pager's own `<li>`.
  const renderRow = (row: BarRow, as: "li" | "div") => {
    const share = total > 0 ? Math.round((row.value / total) * 100) : 0;
    const isActive = active === row.key || selectedKey === row.key;
    const dimmed = (active || selectedKey) && !isActive;
    const name = `${row.label}: ${row.value} ${plural(unit, row.value, unitPlural)}, ${share}%`;
    const hover = {
      onMouseEnter: () => {
        setActive(row.key);
        onHoverKey?.(row.key);
      },
      onMouseLeave: () => {
        setActive(null);
        onHoverKey?.(null);
      },
      onFocus: () => {
        setActive(row.key);
        onHoverKey?.(row.key);
      },
      onBlur: () => {
        setActive(null);
        onHoverKey?.(null);
      },
    };
    const content = (
      <>
        <div className="flex items-center justify-between gap-3 text-sm">
          <span className="flex min-w-0 items-center gap-1.5">
            {row.icon && (
              <row.icon
                className="size-3.5 shrink-0"
                style={{ color: row.color }}
                aria-hidden="true"
              />
            )}
            {row.emoji && (
              <span aria-hidden="true" className="text-sm">
                {row.emoji}
              </span>
            )}
            <span className="truncate">{row.label}</span>
          </span>
          <span className="font-heading shrink-0 font-medium tabular-nums">
            {row.value}
            {/* Said with the number, so the visible text is the whole name. */}
            <span className="sr-only"> {plural(unit, row.value, unitPlural)},</span>
            <span className="text-muted-foreground ml-1.5 text-xs font-normal">
              {share}%
            </span>
          </span>
        </div>
        {/* Track then bar. A zero stays a zero-width bar, never a sliver. */}
        <div className="bg-muted mt-1 h-2.5 overflow-hidden rounded-r-[4px]">
          <div
            className={cn(
              "h-full rounded-r-[4px] transition-[width,opacity] duration-300",
              dimmed && "opacity-60",
            )}
            style={{
              width: `${(row.value / max) * 100}%`,
              backgroundColor: row.color,
            }}
          />
        </div>
      </>
    );
    const ring =
      "focus-visible:ring-ring/50 relative rounded-md outline-none focus-visible:ring-3";

    if (onSelect) {
      const button = (
        <button
          type="button"
          {...hover}
          onClick={() => onSelect(row.key)}
          aria-pressed={selectedKey === row.key}
          className={cn(ring, "hover:bg-accent/40 -mx-1 block w-[calc(100%+0.5rem)] px-1 py-0.5 text-left")}
        >
          {content}
        </button>
      );
      return as === "li" ? <li key={row.key}>{button}</li> : button;
    }
    // Keyboard users reach the same detail a pointer gets on hover.
    const Row = as;
    return (
      <Row key={row.key} tabIndex={0} {...hover} className={ring} aria-label={name}>
        {content}
      </Row>
    );
  };

  if (pageSize && rows.length > pageSize) {
    return (
      <SlidePager
        items={rows}
        pageSize={pageSize}
        getKey={(row) => row.key}
        renderItem={(row) => renderRow(row, "div")}
        listLabel={label}
        listClassName="flex flex-col gap-2.5 px-2 py-1"
        itemClassName=""
        // The frame clips the slide; this leaves room inside it for a row's
        // hover background and focus ring.
        frameClassName="-mx-2 -my-1"
        // The pointer leaving a row that slid away fires no event, so the
        // hover is cleared here or the new page would stay dimmed.
        onPageChange={() => {
          setActive(null);
          onHoverKey?.(null);
        }}
      />
    );
  }

  return (
    <ul aria-label={label} className="flex flex-col gap-2.5">
      {rows.map((row) => renderRow(row, "li"))}
    </ul>
  );
}

export type WeekCount = { week_start: string; count: number };

const VIEW_W = 320;
const VIEW_H = 120;
const PAD_TOP = 18;
const PAD_BOTTOM = 18;
const BAR_W = 22;

/**
 * Assessments submitted per week. One series, so one hue and no legend — the
 * card title names it. Empty weeks stay on the axis as gaps above the
 * baseline: a lapse in monitoring is what an Officer is looking for.
 */
export function WeeklyColumns({ weeks }: { weeks: WeekCount[] }) {
  if (weeks.length === 0) return null;

  const total = weeks.reduce((sum, w) => sum + w.count, 0);
  const latest = weeks[weeks.length - 1];

  return (
    <ColumnChart
      columns={weeks.map((week) => ({
        key: week.week_start,
        axisLabel: formatShortDate(week.week_start),
        title: `Week of ${formatDisplayDate(week.week_start)}`,
        tableLabel: formatDisplayDate(week.week_start),
        count: week.count,
      }))}
      unit="assessment"
      tableHeading="Week of"
      tableTitle="Weekly assessments"
      summary={
        total === 0
          ? `No assessments in the last ${weeks.length} weeks.`
          : `${total} assessment${total === 1 ? "" : "s"} in the last ${weeks.length} weeks · ${latest.count} this week.`
      }
      name={`Assessments per week, ${weeks.length} weeks. ${total} in total, ${latest.count} this week.`}
      labelIndex={weeks.length - 1}
      axisEvery={2}
    />
  );
}

/**
 * Where each piece of a stacked column sits, bottom first. A 2px gap is
 * left under every piece but the lowest, so neighbouring colours stay apart.
 */
function stackSegments(
  segments: NonNullable<Column["segments"]>,
  peak: number,
  plotH: number,
  baseline: number,
) {
  let floor = baseline;
  return segments
    .filter((seg) => seg.count > 0)
    .map((seg, i) => {
      const h = (seg.count / peak) * plotH;
      const bottom = floor - (i > 0 ? 2 : 0);
      const top = floor - h;
      floor = top;
      return { key: seg.key, color: seg.color, top, bottom: Math.max(top + 1, bottom) };
    });
}

export type Column = {
  key: string;
  /** Short label under the column, e.g. "Sep 14" or "Oct". */
  axisLabel: string;
  /** Tooltip heading, e.g. "Week of September 14, 2026". */
  title: string;
  /** First cell of the numbers table. */
  tableLabel: string;
  count: number;
  /**
   * Optional: the column split into coloured pieces, bottom first, which
   * must add up to `count` (the farmer's harvest graph colours each month's
   * bar by crop). Without it the column is one piece in the primary colour.
   */
  segments?: { key: string; color: string; count: number }[];
};

/**
 * Vertical columns for one series over time. One hue and no legend — the
 * card title names the series. Zero stays a gap above the baseline.
 */
export function ColumnChart({
  columns,
  unit,
  summary,
  name,
  tableHeading,
  tableTitle = "The numbers",
  labelIndex,
  axisEvery = 1,
  onHoverIndex,
  onSelectIndex,
  selectedIndex = null,
  height = VIEW_H,
}: {
  columns: Column[];
  /** Singular noun, e.g. "assessment". */
  unit: string;
  /** The sentence above the chart that states the takeaway. */
  summary: string;
  /** Accessible description of the whole chart. */
  name: string;
  tableHeading: string;
  /** Heading of the "Show numbers" pop-up. */
  tableTitle?: string;
  /** The one column that carries its value as a direct label. */
  labelIndex?: number;
  /** Label every Nth column on the axis (the last is always labelled). */
  axisEvery?: number;
  /** Called with a column's index as the pointer or focus enters it, null as it leaves. */
  onHoverIndex?: (index: number | null) => void;
  /** Makes each column a toggle, e.g. to keep its details open. */
  onSelectIndex?: (index: number) => void;
  /** The column currently selected through `onSelectIndex`, if any. */
  selectedIndex?: number | null;
  /** Drawing height in pixels, for a chart that is the page's main picture. */
  height?: number;
}) {
  const [active, setActive] = useState<number | null>(null);
  const [showTable, setShowTable] = useState(false);
  const boxRef = useRef<HTMLDivElement>(null);
  // The drawing is sized to the real pixel width of its card, so the chart
  // keeps one height and its text stays true to size whether the card is
  // half the page, the full page, or a phone screen.
  const [viewW, setViewW] = useState(VIEW_W);

  useEffect(() => {
    const box = boxRef.current;
    if (!box || typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(([entry]) => {
      const width = Math.round(entry.contentRect.width);
      if (width > 0) setViewW(width);
    });
    observer.observe(box);
    return () => observer.disconnect();
  }, []);

  if (columns.length === 0) return null;

  const peak = Math.max(...columns.map((c) => c.count), 1);
  const slot = viewW / columns.length;
  const plotH = height - PAD_TOP - PAD_BOTTOM;
  const baseline = height - PAD_BOTTOM;
  const barW = Math.min(BAR_W, slot * 0.6);
  const shown = active;
  // A selected column stays highlighted after the pointer leaves it.
  const focused = active ?? selectedIndex;

  const enter = (i: number) => {
    setActive(i);
    onHoverIndex?.(i);
  };
  const leave = () => {
    setActive(null);
    onHoverIndex?.(null);
  };

  return (
    <div>
      <p className="text-muted-foreground text-sm">{summary}</p>

      <div ref={boxRef} className="relative mt-3">
        <svg
          viewBox={`0 0 ${viewW} ${height}`}
          className="h-auto w-full overflow-visible"
          // Its columns are buttons when they can be picked, and an image
          // may not hold controls.
          role={onSelectIndex ? "group" : "img"}
          aria-label={name}
        >
          <line
            x1={0}
            x2={viewW}
            y1={baseline}
            y2={baseline}
            stroke="var(--border)"
            strokeWidth={1}
          />
          {columns.map((column, i) => {
            const h = (column.count / peak) * plotH;
            const x = i * slot + (slot - barW) / 2;
            const y = baseline - h;
            const isLast = i === columns.length - 1;
            // Rounded data-end, square at the baseline.
            const r = Math.min(4, h);
            const path =
              h === 0
                ? ""
                : `M${x},${baseline} V${y + r} Q${x},${y} ${x + r},${y} H${x + barW - r} Q${x + barW},${y} ${x + barW},${y + r} V${baseline} Z`;
            const showAxis =
              isLast || (columns.length - 1 - i) % axisEvery === 0;
            return (
              <g
                key={column.key}
                onMouseEnter={() => enter(i)}
                onMouseLeave={leave}
                {...(onSelectIndex && {
                  role: "button",
                  tabIndex: 0,
                  "aria-pressed": selectedIndex === i,
                  // Starts with the text drawn in the column, so a voice user
                  // can say what they see.
                  "aria-label": [
                    i === labelIndex && shown === null ? column.count : null,
                    showAxis ? column.axisLabel : null,
                    `${column.title}: ${column.count} ${plural(unit, column.count)}`,
                  ]
                    .filter((part) => part !== null)
                    .join(", "),
                  onClick: () => onSelectIndex(i),
                  onFocus: () => enter(i),
                  onBlur: leave,
                  onKeyDown: (event: React.KeyboardEvent) => {
                    if (event.key === "Enter" || event.key === " ") {
                      event.preventDefault();
                      onSelectIndex(i);
                    }
                  },
                  className: "cursor-pointer outline-none focus-visible:[&>rect:first-child]:fill-[var(--accent)]",
                })}
              >
                {/* A hit target the full height of the slot, bigger than the bar. */}
                <rect x={i * slot} y={0} width={slot} height={height} fill="transparent" />
                {path &&
                  (column.segments && column.segments.length > 0 ? (
                    <g opacity={focused !== null && focused !== i ? 0.45 : 1}>
                      {stackSegments(column.segments, peak, plotH, baseline).map((seg, s, all) =>
                        s === all.length - 1 ? (
                          // The top piece carries the rounded data-end.
                          <path
                            key={seg.key}
                            d={`M${x},${seg.bottom} V${seg.top + Math.min(4, seg.bottom - seg.top)} Q${x},${seg.top} ${x + Math.min(4, seg.bottom - seg.top)},${seg.top} H${x + barW - Math.min(4, seg.bottom - seg.top)} Q${x + barW},${seg.top} ${x + barW},${seg.top + Math.min(4, seg.bottom - seg.top)} V${seg.bottom} Z`}
                            fill={seg.color}
                          />
                        ) : (
                          <rect
                            key={seg.key}
                            x={x}
                            y={seg.top}
                            width={barW}
                            height={seg.bottom - seg.top}
                            fill={seg.color}
                          />
                        ),
                      )}
                    </g>
                  ) : (
                    <path
                      d={path}
                      fill="var(--primary)"
                      opacity={focused !== null && focused !== i ? 0.45 : 1}
                    />
                  ))}
                {/* One direct label; the rest are on hover or in the table. */}
                {i === labelIndex && shown === null && (
                  <text
                    x={x + barW / 2}
                    y={y - 5}
                    textAnchor="middle"
                    className="fill-foreground text-[10px] font-medium"
                  >
                    {/* The trailing space keeps this apart from the axis label
                        below in the column's text ("2 Dec", not "2Dec"), which
                        must match the start of its accessible name. */}
                    {`${column.count} `}
                  </text>
                )}
                {showAxis && (
                  <text
                    x={i * slot + slot / 2}
                    y={height - 4}
                    textAnchor="middle"
                    className="fill-muted-foreground text-[9px]"
                  >
                    {column.axisLabel}
                  </text>
                )}
              </g>
            );
          })}
        </svg>

        {shown !== null && (
          <div
            role="status"
            className="bg-popover border-border pointer-events-none absolute top-0 z-10 -translate-x-1/2 rounded-lg whitespace-nowrap border px-2.5 py-1.5 text-xs shadow-md"
            style={{
              left: `${((shown * slot + slot / 2) / viewW) * 100}%`,
            }}
          >
            <p className="text-muted-foreground">{columns[shown].title}</p>
            <p className="font-heading font-medium tabular-nums">
              {columns[shown].count} {plural(unit, columns[shown].count)}
            </p>
          </div>
        )}
      </div>

      <NumbersDialog
        open={showTable}
        onOpenChange={setShowTable}
        title={tableTitle}
        summary={summary}
        heading={tableHeading}
        unit={unit}
        rows={columns.map((column) => ({ key: column.key, label: column.tableLabel, count: column.count }))}
      />
    </div>
  );
}

/**
 * "Show numbers" as a pop-up rather than a table that stretches the card:
 * every row with its count and a bar, the highest one marked, and the
 * total along the bottom.
 */
export function NumbersDialog({
  open,
  onOpenChange,
  title,
  summary,
  heading,
  unit,
  rows,
  triggerLabel = "Show numbers",
  countHeading,
  totalLabel = "Total",
  totalText,
  emptyText,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: string;
  summary: string;
  heading: string;
  /** Singular noun, e.g. "assessment"; used for the default wording below. */
  unit: string;
  rows: { key: string; label: string; count: number }[];
  /** Wording for translated screens; English defaults otherwise. */
  triggerLabel?: string;
  countHeading?: string;
  totalLabel?: string;
  totalText?: string;
  /** Shown in place of the rows when there are none. */
  emptyText?: string;
}) {
  const max = Math.max(0, ...rows.map((row) => row.count));
  const total = rows.reduce((sum, row) => sum + row.count, 0);
  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Trigger className="text-primary hover:bg-primary/10 mt-2 inline-flex items-center gap-1.5 self-start rounded-lg px-2 py-1 text-xs font-medium transition-colors">
        <BarChart3 className="size-3.5" aria-hidden="true" />
        {triggerLabel}
      </Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Backdrop className="fixed inset-0 z-50 bg-emerald-950/50 backdrop-blur-sm transition-opacity duration-200 data-[ending-style]:opacity-0 data-[starting-style]:opacity-0" />
        <Dialog.Popup
          className={cn(
            "bg-popover text-popover-foreground fixed top-1/2 left-1/2 z-50 flex max-h-[calc(100vh-2rem)] w-[min(26rem,calc(100vw-2rem))] -translate-x-1/2 -translate-y-1/2 flex-col overflow-hidden rounded-[1.5rem] border border-white/10",
            "shadow-[0_30px_80px_-30px_#065f46] transition-all duration-200 data-[ending-style]:scale-95 data-[ending-style]:opacity-0 data-[starting-style]:scale-95 data-[starting-style]:opacity-0",
          )}
        >
          <div
            className="relative isolate shrink-0 overflow-hidden px-5 pt-5 pb-5 text-white"
            style={{ backgroundImage: "linear-gradient(135deg, #064e3b 0%, #065f46 45%, #0f766e 100%)" }}
          >
            <span
              aria-hidden="true"
              className="absolute -top-14 -right-10 -z-10 size-40 rounded-full opacity-40 blur-3xl"
              style={{ backgroundColor: PALETTE.gold[0] }}
            />
            <div className="flex items-start gap-3">
              <span
                className="flex size-10 shrink-0 items-center justify-center rounded-xl text-amber-950 shadow-[0_10px_24px_-10px_#f59e0b]"
                style={{ backgroundImage: gradient(PALETTE.gold) }}
              >
                <BarChart3 className="size-5" aria-hidden="true" />
              </span>
              <div className="min-w-0 flex-1">
                <Dialog.Title className="text-lg font-semibold tracking-tight">{title}</Dialog.Title>
                <Dialog.Description className="mt-0.5 text-sm text-emerald-50/85">{summary}</Dialog.Description>
              </div>
              <Dialog.Close
                aria-label="Close"
                className="rounded-xl border border-white/20 bg-white/10 p-1.5 text-white/80 transition-colors hover:bg-white/20 hover:text-white"
              >
                <X className="size-4" />
              </Dialog.Close>
            </div>
          </div>

          <div className="overflow-y-auto px-5 py-4">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-muted-foreground text-left text-xs">
                  <th className="pb-2 font-medium">{heading}</th>
                  <th className="pb-2 text-right font-medium capitalize">{countHeading ?? plural(unit, 2)}</th>
                </tr>
              </thead>
              <tbody>
                {rows.length === 0 && emptyText && (
                  <tr className="border-border/60 border-t">
                    <td colSpan={2} className="text-muted-foreground py-3">
                      {emptyText}
                    </td>
                  </tr>
                )}
                {rows.map((row) => {
                  const top = max > 0 && row.count === max;
                  return (
                    <tr key={row.key} className="border-border/60 border-t">
                      <td className="py-2 pr-3">
                        <span className="flex flex-col gap-1">
                          <span className={cn(top && "font-semibold")}>{row.label}</span>
                          <span className="bg-muted block h-1.5 w-full overflow-hidden rounded-full">
                            <span
                              className="block h-full rounded-full"
                              style={{
                                width: `${max ? (100 * row.count) / max : 0}%`,
                                backgroundImage: gradient(top ? PALETTE.gold : PALETTE.forest, 90),
                              }}
                            />
                          </span>
                        </span>
                      </td>
                      <td className="py-2 text-right align-top">
                        <span
                          className="font-heading inline-flex min-w-8 justify-center rounded-full px-2 py-0.5 text-xs font-semibold tabular-nums"
                          style={
                            row.count > 0
                              ? { color: top ? INK.gold : INK.forest, backgroundColor: tint(top ? INK.gold : INK.forest, 14) }
                              : undefined
                          }
                        >
                          {row.count}
                        </span>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          <div className="border-border bg-muted/30 flex shrink-0 items-center justify-between border-t px-5 py-3 text-sm">
            <span className="text-muted-foreground">{totalLabel}</span>
            <span className="font-heading font-semibold tabular-nums">
              {totalText ?? `${total} ${plural(unit, total)}`}
            </span>
          </div>
        </Dialog.Popup>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

function plural(noun: string, count: number, many = `${noun}s`): string {
  return count === 1 ? noun : many;
}
