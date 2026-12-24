"use client";

import { useRouter } from "next/navigation";
import { useActionState, useEffect, useEffectEvent, useId, useRef, useState } from "react";
import { fill, type Dictionary } from "@/i18n/dictionaries";
import type { Locale } from "@/i18n/locales";
import type { TicketPhoto } from "@/lib/api/client";
import { deletePhoto } from "@/lib/photo-actions";
import { shrink } from "@/lib/shrink";
import { ErrorMessage, Hidden, Submit } from "../form-parts";
import { LocalTime } from "../local-time";
import { buttonClass } from "../styles";

export type PhotoProps = { t: Dictionary; lang: Locale; organisation: string; ticket: string };

/** Photos, each opening large. With `open` more can be added. */
export function Photos({ photos, step, open, label, ...props }: PhotoProps & { photos: TicketPhoto[]; step?: string; open: boolean; label: string }) {
  const { t, lang, organisation, ticket } = props;
  const p = t.photos;
  const [shown, setShown] = useState<string>();
  const base = `/${lang}/organisations/${organisation}/tickets/${encodeURIComponent(ticket)}/photos`;
  const at = photos.findIndex(({ id }) => id === shown);
  if (!open && photos.length === 0) return null;
  return (
    <div className="flex flex-col gap-3">
      {photos.length > 0 && (
        <ul aria-label={fill(p.of, { name: label })} className="flex flex-wrap gap-2">
          {photos.map(({ id }, number) => (
            <li key={id} className="animate-enter">
              <button
                type="button"
                onClick={() => setShown(id)}
                aria-label={fill(p.open, { number: String(number + 1), name: label })}
                className="block size-20 overflow-hidden rounded-lg border border-line bg-hover transition-[border-color] hover:border-foreground"
              >
                {/* eslint-disable-next-line @next/next/no-img-element -- small already, and only for those who are signed in */}
                <img src={`${base}/${id}?small`} alt="" loading="lazy" decoding="async" className="size-full object-cover" />
              </button>
            </li>
          ))}
        </ul>
      )}
      {open && <Add {...{ t, base, step, label }} />}
      {at >= 0 && <Large {...props} {...{ base, open, label }} key={shown} photo={photos[at]} before={photos[at - 1]?.id} after={photos[at + 1]?.id} show={setShown} />}
    </div>
  );
}

function Add({ t, base, step, label }: { t: Dictionary; base: string; step?: string; label: string }) {
  const p = t.photos;
  const router = useRouter();
  const id = useId();
  const [left, setLeft] = useState(0);
  const [problem, setProblem] = useState<string>();
  const add = async (files: File[]) => {
    setProblem(undefined);
    setLeft(files.length);
    for (const file of files) {
      const wrong = await send(`${base}/${newId()}${step ? `?step=${step}` : ""}`, await shrink(file));
      if (wrong) {
        const known: Record<string, string> = p.problems;
        setProblem(known[wrong] ?? t.errors.generic);
        break;
      }
      setLeft((left) => left - 1);
    }
    setLeft(0);
    router.refresh();
  };
  const input = useRef<HTMLInputElement>(null);
  const take = () => {
    const files = [...(input.current?.files ?? [])];
    if (files.length === 0) return;
    input.current!.value = "";
    void add(files);
  };
  // Those that were chosen before the page was ready.
  const first = useEffectEvent(take);
  useEffect(() => first(), []);
  return (
    <div className="flex flex-wrap items-center gap-3">
      <label
        htmlFor={id}
        aria-disabled={left > 0 || undefined}
        className={`${buttonClass("secondary", "sm")} cursor-pointer has-focus-visible:outline-2 has-focus-visible:outline-offset-2 aria-disabled:pointer-events-none aria-disabled:opacity-60`}
      >
        <svg aria-hidden viewBox="0 0 24 24" className="size-4" fill="none" stroke="currentColor" strokeWidth="2" strokeLinejoin="round">
          <path d="M4 8h3l2-3h6l2 3h3v11H4z" />
          <circle cx="12" cy="13" r="3.5" />
        </svg>
        {p.add}
        <input
          ref={input}
          id={id}
          type="file"
          accept="image/jpeg,image/png,image/webp"
          multiple
          disabled={left > 0}
          aria-label={fill(p.addTo, { name: label })}
          onChange={take}
          className="sr-only"
        />
      </label>
      <p role="status" className="text-sm text-muted empty:hidden">
        {left > 0 && fill(p.sending, { count: String(left) })}
      </p>
      <p role="alert" className="w-full animate-enter text-sm text-danger empty:hidden">
        {problem}
      </p>
    </div>
  );
}

/** Browsers have randomUUID only over HTTPS, and a phone on the same network may come without it. */
function newId(): string {
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  bytes[6] = (bytes[6] & 0x0f) | 0x40;
  bytes[8] = (bytes[8] & 0x3f) | 0x80;
  const hex = Array.from(bytes, (byte) => byte.toString(16).padStart(2, "0")).join("");
  return hex.replace(/^(.{8})(.{4})(.{4})(.{4})(.{12})$/, "$1-$2-$3-$4-$5");
}

/** What is wrong, or nothing. If no answer comes it is sent once more, which can't add it twice. */
async function send(address: string, image: Blob): Promise<string | undefined> {
  for (const again of [true, false]) {
    try {
      const answer = await fetch(address, { method: "PUT", body: image });
      if (answer.ok) return undefined;
      if (answer.status < 500 || !again) return ((await answer.json().catch(() => ({}))) as { code?: string }).code ?? "unknown";
    } catch {
      if (!again) return "unreachable";
    }
  }
}

type LargeProps = PhotoProps & { base: string; open: boolean; label: string; photo: TicketPhoto; before?: string; after?: string; show: (id?: string) => void };

function Large({ t, lang, organisation, ticket, base, open, label, photo, before, after, show }: LargeProps) {
  const p = t.photos;
  const dialog = useRef<HTMLDialogElement>(null);
  const [state, action, pending] = useActionState(deletePhoto, {});
  useEffect(() => dialog.current?.showModal(), []);
  const step = (id: string | undefined, name: string, sign: string) =>
    (before || after) && (
      <button type="button" disabled={!id} onClick={() => show(id)} aria-label={name} className={buttonClass("secondary", "sm")}>
        {sign}
      </button>
    );
  return (
    <dialog
      ref={dialog}
      aria-label={label}
      onClose={() => show(undefined)}
      onKeyDown={(event) => {
        const next = { ArrowLeft: before, ArrowRight: after }[event.key];
        if (next) show(next);
      }}
      className="m-auto w-fit max-w-[calc(100vw-2rem)] rounded-xl border border-line bg-surface p-3 text-foreground shadow-lg backdrop:bg-black/70"
    >
      <div className="flex flex-col gap-3">
        {/* eslint-disable-next-line @next/next/no-img-element -- only for those who are signed in */}
        <img src={`${base}/${photo.id}`} alt={label} width={photo.width} height={photo.height} className="mx-auto h-auto max-h-[75dvh] w-auto max-w-full rounded-lg bg-hover" />
        <div className="flex flex-wrap items-center justify-between gap-3">
          <p className="text-sm text-muted">
            {photo.by ?? t.history.someone} · <LocalTime lang={lang} at={photo.at} />
          </p>
          <div className="flex flex-wrap gap-2">
            {step(before, p.before, "←")}
            {step(after, p.after, "→")}
            {open && (
              <form action={action}>
                <Hidden lang={lang} organisation={organisation} ticket={ticket} photo={photo.id} />
                <Submit pending={pending} variant="danger" size="sm">
                  {p.delete}
                </Submit>
              </form>
            )}
            <button type="button" autoFocus onClick={() => dialog.current?.close()} className={buttonClass("secondary", "sm")}>
              {p.close}
            </button>
          </div>
        </div>
        <ErrorMessage state={state} />
      </div>
    </dialog>
  );
}
