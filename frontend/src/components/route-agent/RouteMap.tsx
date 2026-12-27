import { useEffect, useRef, useState } from "react";
import "leaflet/dist/leaflet.css";
import type { Itinerary } from "@/lib/itinerary";

const colors = {
  LUNCH: "#b45309",
  FUEL: "#4338ca",
  OPTIONAL: "#047857",
  WASHROOM: "#0369a1",
  LODGING: "#9333ea",
  OVERNIGHT: "#9333ea",
  ARRIVAL: "#111827",
};

export function RouteMap({ plan }: { plan: Itinerary }) {
  const host = useRef<HTMLDivElement>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let disposed = false;
    let map: import("leaflet").Map | undefined;
    import("leaflet")
      .then((L) => {
        if (!host.current || disposed) return;
        const canvas = (map = L.map(host.current, { scrollWheelZoom: false }));
        L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
          maxZoom: 19,
          attribution:
            '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
        }).addTo(canvas);
        const bounds = L.latLngBounds([]);
        function pin(
          p: { lat?: number; lon?: number; name: string },
          color: string,
          label: string,
        ) {
          if (p.lat == null || p.lon == null) return;
          const node = document.createElement("span");
          node.textContent = label + " · " + p.name;
          L.circleMarker([p.lat, p.lon], {
            radius: 8,
            color: "white",
            weight: 2,
            fillColor: color,
            fillOpacity: 1,
          })
            .bindPopup(node)
            .addTo(canvas);
          bounds.extend([p.lat, p.lon]);
        }
        for (const day of plan.days) {
          if (day.path?.length) {
            const line = L.polyline(day.path, { color: "#16665f", weight: 4 }).addTo(canvas);
            bounds.extend(line.getBounds());
          }
          for (const stop of day.stops)
            if (stop.selected !== false)
              pin(
                stop,
                stop.via ? "#be123c" : colors[stop.kind],
                stop.via ? "Required via" : stop.kind,
              );
        }
        if (plan.origin) pin(plan.origin, "#111827", "Start");
        if (bounds.isValid()) canvas.fitBounds(bounds, { padding: [24, 24], maxZoom: 14 });
      })
      .catch(() => {
        if (!disposed) setFailed(true);
      });
    return () => {
      disposed = true;
      map?.remove();
    };
  }, [plan]);
  return failed ? (
    <p>Map preview unavailable. Directions are below.</p>
  ) : (
    <div
      ref={host}
      aria-label="Route and selected stops"
      className="relative isolate h-72 rounded-xl border"
    />
  );
}
