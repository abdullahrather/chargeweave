"use client";

import "maplibre-gl/dist/maplibre-gl.css";
import type * as MapLibre from "maplibre-gl";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import type { Dictionary } from "@/i18n/dictionaries";
import type { Position } from "@/lib/map";
import { mapUrl } from "@/lib/map-url";

export type Shown = { gl: typeof MapLibre; map: MapLibre.Map };

const EUROPE: MapLibre.LngLatBoundsLike = [-11, 36, 31, 61];

export function boundsOf(positions: Position[]): MapLibre.LngLatBoundsLike {
  if (positions.length === 0) return EUROPE;
  const latitudes = positions.map(({ latitude }) => latitude);
  const longitudes = positions.map(({ longitude }) => longitude);
  const least = (values: number[]) => values.reduce((a, b) => Math.min(a, b));
  const most = (values: number[]) => values.reduce((a, b) => Math.max(a, b));
  return [least(longitudes), least(latitudes), most(longitudes), most(latitudes)];
}

/**
 * A map in the colours of the page. What is on it comes from `children`, and stays when the background can't
 * be loaded. `start` is what it shows first: later changes don't move the map away from what someone looks at.
 */
export function BaseMap({
  t,
  start,
  className,
  scrollsWithPage,
  inAddress,
  children,
}: {
  t: Dictionary;
  start: Position[];
  className: string;
  /** Leaves the wheel to the page, unless Ctrl is held. */
  scrollsWithPage?: boolean;
  /** Keeps what it shows in the page's address, so that going back or a link leads to the same place. */
  inAddress?: boolean;
  children: (shown: Shown) => ReactNode;
}) {
  const container = useRef<HTMLDivElement>(null);
  const first = useRef({ t, start, scrollsWithPage, inAddress });
  const [shown, setShown] = useState<Shown>();
  const [problem, setProblem] = useState<"failed" | "noBackground">();

  useEffect(() => {
    const { t, start, scrollsWithPage, inAddress } = first.current;
    const dark = matchMedia("(prefers-color-scheme: dark)");
    const style = () => `${mapUrl}/styles/${dark.matches ? "dark" : "positron"}`;
    let map: MapLibre.Map | undefined;
    let left = false;
    const recolour = () => map?.setStyle(style());

    import("maplibre-gl")
      .then((gl) => {
        if (left || !container.current) return;
        gl.setWorkerUrl(new URL("maplibre-gl/dist/maplibre-gl-worker.mjs", import.meta.url).href);
        map = new gl.Map({
          container: container.current,
          style: style(),
          bounds: boundsOf(start),
          fitBoundsOptions: { padding: 64, maxZoom: 14 },
          maxZoom: 18,
          hash: inAddress,
          dragRotate: false,
          pitchWithRotate: false,
          touchPitch: false,
          // On a phone, one finger scrolls the page.
          cooperativeGestures: scrollsWithPage || matchMedia("(pointer: coarse)").matches,
          locale: {
            "Map.Title": t.map.map,
            "NavigationControl.ZoomIn": t.map.zoomIn,
            "NavigationControl.ZoomOut": t.map.zoomOut,
            "AttributionControl.ToggleAttribution": t.map.credits,
            "CooperativeGesturesHandler.WindowsHelpText": t.map.scroll,
            "CooperativeGesturesHandler.MacHelpText": t.map.scrollMac,
            "CooperativeGesturesHandler.MobileHelpText": t.map.twoFingers,
          },
        });
        map.touchZoomRotate.disableRotation();
        map.keyboard.disableRotation();
        map.addControl(new gl.NavigationControl({ showCompass: false }), "top-right");
        map.on("style.load", () => setProblem(undefined));
        map.on("error", () => {
          if (!map?.isStyleLoaded()) setProblem("noBackground");
        });
        dark.addEventListener("change", recolour);
        setShown({ gl, map });
      })
      .catch((error: unknown) => {
        console.error("The map can't be shown", error);
        if (!left) setProblem("failed");
      });

    return () => {
      left = true;
      dark.removeEventListener("change", recolour);
      map?.remove();
      setShown(undefined);
    };
  }, []);

  return (
    <div className={`relative overflow-hidden bg-hover ${className}`}>
      <div ref={container} className="absolute! inset-0" />
      {shown && children(shown)}
      <p role="status" className="absolute top-3 left-3 max-w-[70%] rounded-lg border border-line bg-surface px-3 py-2 text-sm shadow-xs empty:hidden">
        {problem && t.map[problem]}
      </p>
    </div>
  );
}

/** Something on the map that stays at its position. */
export function Marker({ shown: { gl, map }, position, anchor, children }: { shown: Shown; position: Position; anchor: MapLibre.PositionAnchor; children: ReactNode }) {
  const [element] = useState(() => document.createElement("div"));
  const { latitude, longitude } = position;
  useEffect(() => {
    const marker = new gl.Marker({ element, anchor }).setLngLat([longitude, latitude]).addTo(map);
    return () => void marker.remove();
  }, [gl, map, element, anchor, latitude, longitude]);
  return createPortal(children, element);
}
