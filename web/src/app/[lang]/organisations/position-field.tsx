"use client";

import { useEffect, useState } from "react";
import type { Dictionary } from "@/i18n/dictionaries";
import type { Site } from "@/lib/api/client";
import type { FormState } from "@/lib/form-state";
import { readPosition, writePosition, type Position } from "@/lib/map";
import { Field } from "../form-parts";
import { BaseMap, Marker, type Shown } from "./base-map";

/** Where a site is: typed, or chosen on the map. */
export function PositionField({ t, site, around, state }: { t: Dictionary; site?: Site; around: Position[]; state: FormState }) {
  const [text, setText] = useState(site?.position ? writePosition(site.position) : "");
  const position = readPosition(text);
  return (
    <div className="flex flex-col gap-3">
      <Field name="position" label={t.map.position} hint={t.map.positionHint} state={state} optional value={text} onChange={setText} />
      <BaseMap t={t} start={position ? [position] : around} className="h-72 rounded-xl border border-line" scrollsWithPage>
        {(shown) => (
          <>
            <Choose shown={shown} position={position} choose={(chosen) => setText(writePosition(chosen))} />
            {position && (
              <Marker shown={shown} position={position} anchor="bottom">
                <svg aria-hidden viewBox="0 0 32 40" className="h-10 w-8 animate-enter drop-shadow-md">
                  <path d="M16 39C9 30 2 23.5 2 15.5a14 14 0 0 1 28 0C30 23.5 23 30 16 39Z" className="fill-primary stroke-surface" strokeWidth="2" />
                  <circle cx="16" cy="15.5" r="5" className="fill-on-primary" />
                </svg>
              </Marker>
            )}
          </>
        )}
      </BaseMap>
    </div>
  );
}

function Choose({ shown: { map }, position, choose }: { shown: Shown; position: Position | null; choose: (position: Position) => void }) {
  useEffect(() => {
    const { unsubscribe } = map.on("click", ({ lngLat }) => {
      const { lat, lng } = lngLat.wrap();
      choose({ latitude: lat, longitude: lng });
    });
    return unsubscribe;
  }, [map, choose]);

  const { latitude, longitude } = position ?? {};
  useEffect(() => {
    if (latitude === undefined || longitude === undefined) return;
    // Typed coordinates can be anywhere; what was clicked is in sight already.
    if (!map.getBounds().contains([longitude, latitude])) map.jumpTo({ center: [longitude, latitude], zoom: Math.max(map.getZoom(), 12) });
  }, [map, latitude, longitude]);
  return null;
}
