"use client";

import Link from "next/link";
import { useEffect, useRef, useState, useTransition, type KeyboardEvent, type MouseEvent, type PointerEvent } from "react";
import { fill, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import { fillRows, put, sizeOf, takeOff, type Plan, type Spot } from "@/lib/site-plan";
import { arrangeSite } from "@/lib/station-actions";
import { buttonClass, cardClass } from "../styles";
import { squares } from "./plan-squares";

type Drag = { id: string; x: number; y: number; over: Spot | null };

const LEAST = { columns: 6, rows: 4 };
// Pixels. Less than this is a click.
const DRAGS = 5;
const STEPS: Record<string, Spot> = {
  ArrowLeft: { column: -1, row: 0 },
  ArrowRight: { column: 1, row: 0 },
  ArrowUp: { column: 0, row: -1 },
  ArrowDown: { column: 0, row: 1 },
};

/** Puts the stations of a site where they are: by dragging, by choosing a square, or with the keyboard. */
export function PlanEditor({
  t,
  lang,
  organisation,
  site,
  stations,
  back,
}: {
  t: Dictionary;
  lang: Locale;
  organisation: string;
  site: string;
  stations: { id: string; name: string; spot: Spot | null }[];
  back: string;
}) {
  const p = t.sitePlan;
  const [plan, setPlan] = useState<Plan>(() => Object.fromEntries(stations.flatMap(({ id, spot }) => (spot ? [[id, spot]] : []))));
  const [chosen, setChosen] = useState<string>();
  const [drag, setDrag] = useState<Drag>();
  const [note, setNote] = useState("");
  const [error, setError] = useState<string>();
  const [pending, start] = useTransition();
  const board = useRef<HTMLDivElement>(null);
  const began = useRef<{ x: number; y: number }>(undefined);
  // The browser clicks after a drag, too.
  const dragged = useRef(false);
  // A button that goes from below onto the plan is a new one.
  const focus = useRef<string>(undefined);

  const size = sizeOf(plan, 2, LEAST);
  const tray = stations.filter(({ id }) => !plan[id]);
  const nameOf = (id: string) => stations.find((station) => station.id === id)?.name ?? "";

  useEffect(() => {
    if (focus.current) document.getElementById(`plan-${focus.current}`)?.focus();
    focus.current = undefined;
  }, [plan]);

  const move = (id: string, spot: Spot) => {
    const next = put(plan, id, spot);
    if (next === plan) {
      if (!plan[id]) setNote(p.taken);
      return;
    }
    if (!plan[id]) focus.current = id;
    setPlan(next);
    setNote(fill(p.isAt, { name: nameOf(id), column: String(spot.column + 1), row: String(spot.row + 1) }));
  };
  const remove = (id: string) => {
    focus.current = id;
    setPlan(takeOff(plan, id));
    setChosen(undefined);
    setNote(fill(p.isOff, { name: nameOf(id) }));
  };

  /** The square at a place on the screen. */
  const squareAt = (x: number, y: number): Spot | null => {
    const box = board.current?.getBoundingClientRect();
    if (!box || x < box.left || y < box.top || x >= box.right || y >= box.bottom) return null;
    return {
      column: Math.min(size.columns - 1, Math.floor(((x - box.left) / box.width) * size.columns)),
      row: Math.min(size.rows - 1, Math.floor(((y - box.top) / box.height) * size.rows)),
    };
  };

  const isOver = (spot?: Spot) => Boolean(spot && drag?.over?.column === spot.column && drag.over.row === spot.row);

  const tile = (id: string) => ({
    id: `plan-${id}`,
    type: "button" as const,
    "aria-pressed": chosen === id,
    onPointerDown: (event: PointerEvent<HTMLButtonElement>) => {
      if (event.button !== 0) return;
      event.currentTarget.setPointerCapture(event.pointerId);
      began.current = { x: event.clientX, y: event.clientY };
      dragged.current = false;
    },
    onPointerMove: ({ clientX, clientY }: PointerEvent) => {
      const from = began.current;
      if (!from) return;
      const [x, y] = [clientX - from.x, clientY - from.y];
      if (!dragged.current && Math.hypot(x, y) < DRAGS) return;
      dragged.current = true;
      setChosen(undefined);
      setDrag({ id, x, y, over: squareAt(clientX, clientY) });
    },
    onPointerUp: () => {
      began.current = undefined;
      if (drag?.over) move(id, drag.over);
      setDrag(undefined);
    },
    onPointerCancel: () => {
      began.current = undefined;
      setDrag(undefined);
    },
    onClick: (event: MouseEvent) => {
      event.stopPropagation();
      const keyboard = event.detail === 0;
      if (dragged.current && !keyboard) return;
      // No square can be chosen with the keyboard.
      if (keyboard && !plan[id]) {
        const spot = fillRows(plan, [id], size.columns)[id];
        if (spot) move(id, spot);
        return;
      }
      if (chosen && chosen !== id && plan[id]) {
        move(chosen, plan[id]);
        return setChosen(undefined);
      }
      setChosen(chosen === id ? undefined : id);
      setNote(chosen === id ? "" : fill(p.chosen, { name: nameOf(id) }));
    },
    onKeyDown: (event: KeyboardEvent<HTMLButtonElement>) => {
      const spot = plan[id];
      const step = STEPS[event.key];
      if (spot && step) {
        event.preventDefault();
        move(id, { column: spot.column + step.column, row: spot.row + step.row });
        const button = event.currentTarget;
        requestAnimationFrame(() => button.scrollIntoView({ block: "nearest", inline: "nearest" }));
      } else if (spot && (event.key === "Delete" || event.key === "Backspace")) {
        event.preventDefault();
        remove(id);
      }
    },
    style: drag?.id === id ? { transform: `translate(${drag.x}px, ${drag.y}px)` } : undefined,
    className: `touch-none select-none rounded-lg border bg-surface px-3 py-2 text-left text-sm font-medium wrap-anywhere shadow-xs transition-[border-color,box-shadow] ${
      drag?.id === id ? "relative z-10 cursor-grabbing border-primary shadow-lg" : `cursor-grab hover:border-foreground aria-pressed:border-primary ${isOver(plan[id]) ? "border-primary" : "border-line"}`
    }`,
  });

  const save = () =>
    start(async () => {
      setError(undefined);
      // It goes back to the plan if all is well.
      setError(await arrangeSite(lang, organisation, site, plan));
    });

  return (
    <div className="flex flex-col gap-6">
      <p className="max-w-2xl text-muted">{p.how}</p>
      <section className="flex flex-col gap-3">
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
          <h2 className="font-semibold tracking-tight">{p.tray}</h2>
          {tray.length > 1 && (
            <button
              type="button"
              onClick={() => {
                focus.current = tray[0].id;
                setPlan(fillRows(plan, tray.map(({ id }) => id), size.columns));
              }}
              className={buttonClass("secondary", "sm")}
            >
              {p.rest}
            </button>
          )}
        </div>
        {tray.length > 0 ? (
          <ul className="flex flex-wrap gap-2">
            {tray.map(({ id, name }) => (
              <li key={id}>
                <button {...tile(id)}>{name}</button>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-sm text-muted">{p.trayEmpty}</p>
        )}
      </section>
      <div className={`${cardClass} relative overflow-auto p-2`}>
        <div
          ref={board}
          role="group"
          aria-label={fill(p.board, { columns: String(size.columns), rows: String(size.rows) })}
          onClick={(event) => {
            const spot = squareAt(event.clientX, event.clientY);
            if (!chosen || !spot) return;
            move(chosen, spot);
            setChosen(undefined);
          }}
          className={squares.board}
          style={squares.size(size, "4.5rem")}
        >
          {Array.from({ length: size.columns * size.rows }, (_, number) => {
            const spot = { column: number % size.columns, row: Math.floor(number / size.columns) };
            return (
              <span
                key={number}
                aria-hidden
                style={squares.at(spot)}
                className={`rounded-lg border border-dashed transition-colors ${isOver(spot) ? "border-primary bg-hover" : "border-line"} ${chosen ? "cursor-pointer hover:border-primary hover:bg-hover" : ""}`}
              />
            );
          })}
          {stations
            .filter(({ id }) => plan[id])
            .map(({ id, name }) => {
              const props = tile(id);
              return (
                <button key={id} {...props} style={{ ...squares.at(plan[id]), ...props.style }}>
                  {name}
                  <span className="sr-only">{`, ${plan[id].column + 1}/${plan[id].row + 1}`}</span>
                </button>
              );
            })}
        </div>
      </div>
      <div className="flex min-h-9 flex-wrap items-center gap-3">
        <p role="status" className="text-sm text-muted empty:hidden">
          {note}
        </p>
        {chosen && plan[chosen] && (
          <button type="button" onClick={() => remove(chosen)} className={buttonClass("secondary", "sm")}>
            {fill(p.takeOff, { name: nameOf(chosen) })}
          </button>
        )}
      </div>
      {error && (
        <p role="alert" className="text-danger">
          {error}
        </p>
      )}
      <div className="flex flex-wrap gap-3">
        <button type="button" disabled={pending} onClick={save} className={buttonClass()}>
          {p.save}
        </button>
        <Link href={back} className={buttonClass("secondary")}>
          {t.members.cancel}
        </Link>
      </div>
    </div>
  );
}
