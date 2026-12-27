import { useEffect, useRef, useState } from "react";
import type { Day, Stop } from "@/lib/itinerary";
import type { Place } from "@/lib/route-agent-api";
import type { Map as LeafletMap } from "leaflet";
import "leaflet/dist/leaflet.css";

export function StopMap({
  day,
  anchor,
  places,
  selected,
  pick,
}: {
  day: Day;
  anchor: Stop;
  places: Place[];
  selected: Place | undefined;
  pick: (place: Place) => void;
}) {
  const host = useRef<HTMLDivElement>(null);
  const callback = useRef(pick);
  const [map, setMap] = useState<LeafletMap>();
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    callback.current = pick;
  }, [pick]);
  useEffect(() => {
    let disposed = false;
    let instance: LeafletMap | undefined;
    import("leaflet")
      .then((L) => {
        if (disposed || !host.current) return;
        instance = L.map(host.current, { scrollWheelZoom: false, zoomAnimation: false }).setView(
          [anchor.lat!, anchor.lon!],
          12,
        );
        L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
          maxZoom: 19,
          attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
        }).addTo(instance);
        instance.on("click", ({ latlng }) => {
          const lat = Number(latlng.lat.toFixed(6)),
            lon = Number(latlng.wrap().lng.toFixed(6));
          callback.current({ name: "Map pin · " + lat + ", " + lon, lat, lon });
        });
        setMap(instance);
      })
      .catch(() => {
        if (!disposed) setFailed(true);
      });
    return () => {
      disposed = true;
      instance?.remove();
    };
  }, [anchor.lat, anchor.lon]);
  useEffect(() => {
    if (!map) return;
    let disposed = false;
    let layer: import("leaflet").LayerGroup | undefined;
    import("leaflet").then((L) => {
      if (disposed) return;
      const group = (layer = L.layerGroup().addTo(map));
      if (day.path?.length)
        L.polyline(day.path, { interactive: false, color: "#16665f", weight: 4 }).addTo(group);
      const bounds = L.latLngBounds([[anchor.lat!, anchor.lon!]]);
      function mark(p: Place, color: string, radius: number, interactive: boolean) {
        const label = document.createElement("span");
        label.textContent = p.name;
        L.circleMarker([p.lat, p.lon], {
          radius,
          interactive,
          bubblingMouseEvents: false,
          color: "white",
          weight: 2,
          fillColor: color,
          fillOpacity: 1,
        })
          .bindTooltip(label)
          .on("click", () => callback.current(p))
          .addTo(group);
        bounds.extend([p.lat, p.lon]);
      }
      mark(anchor as Place, "#212e29", 7, false);
      places.forEach((p) => mark(p, "#18754f", 9, true));
      if (selected) {
        mark(selected, "#c65b14", 11, false);
        map.setView([selected.lat, selected.lon], 14, { animate: false });
      } else map.fitBounds(bounds, { padding: [20, 20], maxZoom: 13, animate: false });
    });
    return () => {
      disposed = true;
      layer?.remove();
    };
  }, [map, day, anchor, places, selected]);
  return failed ? (
    <p>Map unavailable. You can still search by name.</p>
  ) : (
    <div
      ref={host}
      aria-label="Stop preview map"
      className="relative isolate h-48 rounded-2xl border bg-secondary sm:h-56"
    />
  );
}
