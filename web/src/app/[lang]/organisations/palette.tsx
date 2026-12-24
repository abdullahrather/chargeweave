"use client";

import { useRouter } from "next/navigation";
import { useEffect, useId, useRef, useState, useSyncExternalStore, type KeyboardEvent } from "react";
import type { Dictionary } from "@/i18n/dictionaries";
import { entryOf, hasWords, neighbour, type Entry, type Hit } from "@/lib/palette";

const KINDS = ["page", "station", "site", "ticket", "vehicle", "card"] as const;

const stays = () => () => {};
const onApple = () => /Mac|iPhone|iPad/.test(navigator.platform);

/** A button that opens a search over everything in the organisation. Ctrl K and ⌘ K open it too. */
export function Palette({ t, base, pages }: { t: Dictionary["search"]; base: string; pages: { href: string; label: string }[] }) {
  const router = useRouter();
  const dialog = useRef<HTMLDialogElement>(null);
  const id = useId();
  const [typed, setTyped] = useState("");
  const [found, setFound] = useState<{ query: string; hits: Hit[]; failed?: boolean }>({ query: "", hits: [] });
  const [chosen, setChosen] = useState<string>();
  // Enter was pressed before the answer came.
  const hurried = useRef(false);
  const apple = useSyncExternalStore(stays, onApple, () => false);

  const query = typed.trim();
  const waiting = query !== "" && found.query !== query;
  const entries: Entry[] = [
    ...pages.map(({ href, label }): Entry => ({ kind: "page", href, name: label })).filter(({ name }) => hasWords(name, query)),
    // Until the answer to these words is here, what still fits of the one before.
    ...(query ? found.hits : []).filter((hit) => !waiting || hasWords(`${hit.name} ${hit.about}`, query)).map((hit) => entryOf(base, hit)),
  ];
  const current = entries.find(({ href }) => href === chosen) ?? entries[0];
  const optionId = (entry: Entry) => `${id}-${entries.indexOf(entry)}`;

  function open() {
    setTyped("");
    setChosen(undefined);
    hurried.current = false;
    dialog.current?.showModal();
  }

  function go(entry: Entry) {
    dialog.current?.close();
    router.push(entry.href);
  }

  useEffect(() => {
    const shortcut = (event: globalThis.KeyboardEvent) => {
      if (event.key.toLowerCase() !== "k" || !(event.ctrlKey || event.metaKey) || event.altKey || event.shiftKey) return;
      event.preventDefault();
      // Not on top of another question.
      if (!document.querySelector("dialog[open]")) open();
    };
    document.addEventListener("keydown", shortcut);
    return () => document.removeEventListener("keydown", shortcut);
  }, []);

  useEffect(() => {
    if (!query) return;
    const asked = new AbortController();
    const soon = setTimeout(async () => {
      let hits: Hit[] = [];
      let failed = false;
      try {
        const answer = await fetch(`${base}/search?${new URLSearchParams({ q: query })}`, { signal: asked.signal });
        failed = !answer.ok;
        if (answer.ok) hits = await answer.json();
      } catch {
        failed = true;
      }
      if (asked.signal.aborted) return;
      setFound({ query, hits, failed });
      if (hurried.current && hits.length > 0 && dialog.current?.open) {
        dialog.current.close();
        router.push(entryOf(base, hits[0]).href);
      }
      hurried.current = false;
    }, 120);
    return () => {
      clearTimeout(soon);
      asked.abort();
    };
  }, [query, base, router]);

  useEffect(() => {
    if (chosen) dialog.current?.querySelector('[aria-selected="true"]')?.scrollIntoView({ block: "nearest" });
  }, [chosen]);

  function press(event: KeyboardEvent) {
    if (event.nativeEvent.isComposing) return;
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      setChosen(neighbour(entries, current, event.key === "ArrowDown" ? 1 : -1)?.href);
    } else if (event.key === "Enter") {
      event.preventDefault();
      if (current) go(current);
      else hurried.current = waiting;
    }
  }

  const nothing = entries.length === 0 && !waiting;
  return (
    <>
      <button
        type="button"
        aria-keyshortcuts="Control+K Meta+K"
        aria-haspopup="dialog"
        onClick={open}
        className="flex h-10 shrink-0 items-center gap-2 rounded-lg border border-line bg-surface px-3 text-sm whitespace-nowrap text-muted transition-colors hover:bg-hover hover:text-foreground sm:min-w-56"
      >
        <Glass />
        <span className="max-sm:sr-only">{t.open}</span>
        <kbd aria-hidden className="ml-auto rounded border border-line px-1.5 font-sans text-xs/5 max-sm:hidden">{apple ? "⌘ K" : `${t.control} K`}</kbd>
      </button>
      <dialog
        ref={dialog}
        aria-label={t.open}
        onClick={(event) => {
          // Beside the box, which fills the dialog.
          if (event.target === dialog.current) dialog.current.close();
        }}
        className="mx-auto mt-[12vh] w-full max-w-xl overflow-hidden rounded-xl border border-line bg-surface text-foreground shadow-lg backdrop:bg-black/50 open:animate-enter max-sm:mt-4 max-sm:max-w-[calc(100vw-2rem)]"
      >
        <div className="flex items-center gap-3 border-b-2 border-line px-4 text-muted transition-colors has-[input:focus]:border-link">
          <Glass />
          <input
            autoFocus
            type="text"
            role="combobox"
            aria-label={t.placeholder}
            aria-expanded={entries.length > 0}
            aria-controls={`${id}-list`}
            aria-activedescendant={current && optionId(current)}
            aria-autocomplete="list"
            autoComplete="off"
            autoCapitalize="none"
            spellCheck={false}
            enterKeyHint="go"
            maxLength={100}
            placeholder={t.placeholder}
            value={typed}
            onChange={(event) => {
              setTyped(event.target.value);
              setChosen(undefined);
              hurried.current = false;
            }}
            onKeyDown={press}
            className="h-14 min-w-0 flex-1 bg-transparent text-foreground outline-none! placeholder:text-muted"
          />
          <button type="button" onClick={() => dialog.current?.close()} className="rounded-lg px-2 py-1 text-sm hover:bg-hover hover:text-foreground">
            {t.close}
          </button>
        </div>
        <div id={`${id}-list`} role="listbox" aria-label={t.results} className="max-h-[min(24rem,60vh)] overflow-y-auto p-2 empty:hidden">
          {KINDS.map((kind) => {
            const some = entries.filter((entry) => entry.kind === kind);
            return (
              some.length > 0 && (
                <div key={kind} role="group" aria-labelledby={`${id}-${kind}`} className="not-first:mt-2">
                  <p id={`${id}-${kind}`} role="presentation" className="px-3 py-1.5 text-xs font-medium text-muted">
                    {t.kinds[kind]}
                  </p>
                  {some.map((entry) => (
                    <div
                      key={entry.href}
                      id={optionId(entry)}
                      role="option"
                      aria-selected={entry === current}
                      onClick={() => go(entry)}
                      onPointerMove={() => entry !== current && setChosen(entry.href)}
                      className="flex cursor-pointer flex-wrap items-baseline gap-x-3 rounded-lg px-3 py-2 aria-selected:bg-hover"
                    >
                      <span className="font-medium wrap-anywhere">{entry.name}</span>
                      {entry.about && <span className="text-sm text-muted wrap-anywhere">{entry.about}</span>}
                    </div>
                  ))}
                </div>
              )
            );
          })}
        </div>
        <p role="status" className={nothing || (found.failed && !waiting && query) ? "px-5 py-4 text-muted" : "sr-only"}>
          {!query || waiting ? "" : found.failed ? t.failed : nothing ? t.none : t.count.replace("{count}", String(entries.length))}
        </p>
      </dialog>
    </>
  );
}

function Glass() {
  return (
    <svg aria-hidden viewBox="0 0 20 20" className="size-4 shrink-0" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
      <circle cx="9" cy="9" r="5.5" />
      <path d="m13.5 13.5 3.5 3.5" />
    </svg>
  );
}
