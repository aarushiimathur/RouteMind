import { StopEditor, type Target } from "./StopEditor";
import { RouteMap } from "./RouteMap";
import { sendChat } from "@/lib/route-agent-api";
import { toast } from "sonner";
import { useState, useEffect, useRef } from "react";
import {
  Leaf,
  Droplets,
  ExternalLink,
  Fuel,
  MapPin,
  Mountain,
  Route,
  TriangleAlert,
  UtensilsCrossed,
  BedDouble,
  Flag,
  LockKeyhole,
  Plus,
  ArrowLeftRight,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import { STOP_META, type Itinerary, type Stop, type StopKind } from "@/lib/itinerary";

const ICONS: Record<StopKind, typeof Fuel> = {
  LUNCH: UtensilsCrossed,
  FUEL: Fuel,
  WASHROOM: Droplets,
  OPTIONAL: Mountain,
  LODGING: BedDouble,
  OVERNIGHT: BedDouble,
  ARRIVAL: Flag,
};

const DOT_CLASS: Record<StopKind, string> = {
  LUNCH: "bg-stop-food/12 text-stop-food ring-stop-food/25",
  FUEL: "bg-stop-fuel/12 text-stop-fuel ring-stop-fuel/25",
  WASHROOM: "bg-stop-washroom/12 text-stop-washroom ring-stop-washroom/25",
  OPTIONAL: "bg-stop-see/12 text-stop-see ring-stop-see/25",
  LODGING: "bg-stop-stay/12 text-stop-stay ring-stop-stay/25",
  OVERNIGHT: "bg-stop-stay/12 text-stop-stay ring-stop-stay/25",
  ARRIVAL: "bg-stop-arrive/12 text-stop-arrive ring-stop-arrive/25",
};

function MapsLink({ url }: { url: string }) {
  return (
    <a
      href={url}
      target="_blank"
      rel="noreferrer noopener"
      className="mt-1.5 inline-flex items-center gap-1 text-xs font-medium text-primary underline-offset-2 hover:underline"
    >
      Open in Maps <ExternalLink className="size-3" />
    </a>
  );
}

const dietLabels = {
  confirmed: "Vegetarian options confirmed",
  likely: "Likely vegetarian",
  unknown: "Dietary info unavailable",
  no: "No vegetarian options listed",
};
const washroomLabels = {
  confirmed: "Washroom confirmed",
  restricted: "Washroom access restricted",
  unknown: "Washroom unconfirmed",
  no: "No washroom listed",
};

function StopAmenities({ stop }: { stop: Stop }) {
  if (!stop.dietary && !stop.washroom && !stop.osm) return null;
  return (
    <div className="mt-2 flex flex-wrap items-center gap-1.5">
      {stop.dietary && (
        <span
          className={cn(
            "inline-flex items-center gap-1 rounded-full px-2 py-1 text-xs font-medium",
            stop.dietary === "confirmed"
              ? "bg-primary/10 text-primary"
              : stop.dietary === "likely"
                ? "bg-stop-food/10 text-stop-food"
                : "bg-muted text-muted-foreground",
          )}
        >
          <Leaf aria-hidden className="size-3.5 shrink-0" />
          {dietLabels[stop.dietary]}
        </span>
      )}
      {stop.washroom && (
        <span
          className={cn(
            "inline-flex items-center gap-1 rounded-full px-2 py-1 text-xs font-medium",
            stop.washroom === "confirmed"
              ? "bg-primary/10 text-primary"
              : "bg-muted text-muted-foreground",
          )}
        >
          <Droplets aria-hidden className="size-3.5 shrink-0" />
          {washroomLabels[stop.washroom]}
        </span>
      )}
      {stop.osm && (
        <a
          className="text-xs text-muted-foreground underline underline-offset-2"
          href="https://www.openstreetmap.org/copyright"
          target="_blank"
          rel="noreferrer"
        >
          © OpenStreetMap contributors
        </a>
      )}
    </div>
  );
}

function StopCard({
  stop,
  busy,
  editable,
  replace,
  toggle,
}: {
  stop: Stop;
  busy: boolean;
  editable: boolean;
  replace: () => void;
  toggle: () => void;
}) {
  const Icon = stop.via ? MapPin : ICONS[stop.kind];
  const locked = stop.required || stop.via || stop.kind === "ARRIVAL" || stop.kind === "OVERNIGHT";
  const included = stop.selected !== false;
  return (
    <article
      className={cn(
        "relative rounded-2xl border p-4 transition-colors",
        included ? "bg-card shadow-soft" : "border-dashed bg-muted/40",
      )}
    >
      <div className="flex items-start gap-3">
        <span
          className={cn(
            "grid size-10 shrink-0 place-items-center rounded-full ring-1",
            DOT_CLASS[stop.kind],
          )}
        >
          <Icon className="size-5" />
        </span>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-[11px] font-semibold uppercase tracking-widest text-muted-foreground">
              {stop.via ? "Required via" : STOP_META[stop.kind].label}
            </span>
            {editable &&
              (locked ? (
                <span className="inline-flex items-center gap-1 text-xs text-muted-foreground">
                  <LockKeyhole className="size-3" />
                  {stop.via ? "Required" : "Day endpoint"}
                </span>
              ) : (
                <label className="flex cursor-pointer items-center gap-1.5 text-xs font-medium text-primary">
                  <input
                    type="checkbox"
                    className="size-4 accent-primary"
                    aria-label={"Include " + stop.name}
                    disabled={busy}
                    checked={included}
                    onChange={toggle}
                  />
                  {included ? "Included" : "Include"}
                </label>
              ))}
          </div>
          <p
            className={cn(
              "mt-1 break-words font-display text-lg font-semibold leading-tight",
              !included && "text-muted-foreground",
            )}
          >
            {stop.name}
          </p>
          {included && stop.detail && (
            <p className="mt-1 text-sm text-muted-foreground">{stop.detail}</p>
          )}
          {included && <StopAmenities stop={stop} />}
          {!included && (
            <p className="mt-1 text-xs text-muted-foreground">Excluded from directions</p>
          )}
        </div>
      </div>
      <div className="flex flex-wrap items-center justify-between gap-2 empty:hidden mt-2">
        {stop.mapsUrl && <MapsLink url={stop.mapsUrl} />}
        {editable && (!locked || (stop.kind === "OVERNIGHT" && !stop.via)) && (
          <button
            className="ml-auto inline-flex items-center gap-1.5 rounded-full bg-secondary px-3 py-2 text-xs font-semibold text-secondary-foreground hover:bg-primary hover:text-primary-foreground disabled:opacity-50"
            disabled={busy}
            onClick={replace}
            aria-label={"Replace " + stop.name}
          >
            <ArrowLeftRight className="size-3.5" />
            Replace
          </button>
        )}
      </div>
    </article>
  );
}

export function ItineraryTimeline({
  itinerary: original,
  onChange,
  className,
}: {
  itinerary: Itinerary;
  onChange?: (plan: Itinerary) => Promise<void>;
  className?: string;
}) {
  const [itinerary, setPlan] = useState(original);
  const [busy, setBusy] = useState(false);
  useEffect(() => setPlan(original), [original]);
  const [target, setTarget] = useState<Target>();
  const undoId = useRef<string | number | undefined>(undefined);
  const saving = useRef(false);
  const current = useRef(itinerary);
  useEffect(() => {
    current.current = itinerary;
  }, [itinerary]);
  useEffect(
    () => () => {
      if (undoId.current != null) toast.dismiss(undoId.current);
    },
    [],
  );
  function open(target: Target) {
    if (undoId.current != null) toast.dismiss(undoId.current);
    setTarget(target);
  }
  async function persist(next: Itinerary, previous: Itinerary, undo = false) {
    await onChange?.(next);
    current.current = next;
    setPlan(next);
    setTarget(undefined);
    if (undoId.current != null) toast.dismiss(undoId.current);
    if (undo) {
      toast.success("Change undone");
      return;
    }
    undoId.current = toast.success("Route updated", {
      duration: 8000,
      action: {
        label: "Undo",
        onClick: () => {
          if (!saving.current && JSON.stringify(current.current) === JSON.stringify(next))
            void commit(async () => previous, true);
        },
      },
    });
  }
  async function commit(resolve: () => Promise<Itinerary>, undo = false) {
    if (saving.current) return;
    saving.current = true;
    setBusy(true);
    try {
      await persist(await resolve(), itinerary, undo);
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "Could not save the change. Try again.");
    } finally {
      saving.current = false;
      setBusy(false);
    }
  }
  function toggle(day: number, index: number) {
    return commit(async () => {
      const data = await sendChat({
        message: "Edit stop",
        conversationId: "",
        revision: { plan: itinerary, day, index, action: "toggle", name: "" },
      });
      if (!data.itinerary) throw new Error("No route returned");
      return data.itinerary;
    });
  }
  const [last, setLast] = useState("");
  const storageKey =
    "route-section:" + itinerary.days.flatMap((d) => d.sections?.map((s) => s.url) ?? []).join(";");
  useEffect(() => {
    try {
      setLast(localStorage.getItem(storageKey) ?? "");
    } catch {
      setLast("");
    }
  }, [storageKey]);
  return (
    <div className={cn("space-y-4", className)}>
      <div className="rounded-2xl border bg-card p-4 shadow-soft sm:p-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <p className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
              <Route className="size-3.5" /> Trip
            </p>
            <h3 className="mt-1 font-display text-xl font-semibold text-balance-tight">
              {itinerary.route ?? "Your route"}
            </h3>
            {itinerary.stats ? (
              <p className="mt-1 text-sm text-muted-foreground">{itinerary.stats}</p>
            ) : null}
          </div>
          {itinerary.mapsUrl ? (
            <a
              href={itinerary.mapsUrl}
              target="_blank"
              rel="noreferrer noopener"
              className={cn(
                "items-center gap-1.5 rounded-full bg-secondary px-3 py-1.5 text-xs font-semibold text-secondary-foreground transition-colors hover:bg-primary hover:text-primary-foreground",
                itinerary.longRoute ? "hidden md:inline-flex" : "inline-flex",
              )}
            >
              <MapPin className="size-3.5" />{" "}
              {itinerary.longRoute ? "Full route (desktop)" : "Full route"}
            </a>
          ) : null}
        </div>

        {itinerary.traffic ? (
          <div className="mt-4 flex gap-2.5 rounded-xl border border-traffic/30 bg-traffic/10 p-3">
            <TriangleAlert className="mt-0.5 size-4 shrink-0 text-traffic" />
            <div>
              <p className="text-xs font-semibold uppercase tracking-wide text-traffic">Traffic</p>
              <p className="mt-0.5 text-sm leading-relaxed">{itinerary.traffic}</p>
            </div>
          </div>
        ) : null}
      </div>

      {itinerary.origin && <RouteMap plan={itinerary} />}
      {busy && <p role="status">Recalculating route…</p>}
      {itinerary.days.map((day, d) => (
        <div key={day.index} className="rounded-2xl border bg-card p-4 shadow-soft sm:p-5">
          <div className="mb-4 flex flex-wrap items-center gap-2">
            <Badge className="rounded-full bg-primary px-2.5 text-primary-foreground hover:bg-primary">
              Day {day.index}
            </Badge>
            {day.stats ? <span className="text-xs text-muted-foreground">{day.stats}</span> : null}
          </div>
          {day.route ? (
            <p className="mb-4 font-display text-base font-semibold text-balance-tight">
              {day.route}
            </p>
          ) : null}
          {day.warning && <p className="mb-3 text-sm text-traffic">{day.warning}</p>}
          {day.sections?.map((part, i) => (
            <a
              key={i}
              className="mb-3 block rounded-lg bg-secondary p-3 text-sm font-medium"
              href={part.url}
              target="_blank"
              rel="noopener noreferrer"
              onClick={() => {
                setLast(part.url);
                try {
                  localStorage.setItem(storageKey, part.url);
                } catch {
                  /* private browsing */
                }
              }}
            >
              Google Maps · {day.sections!.length > 1 && `Part ${i + 1} · `}
              {part.label} ↗ {last === part.url && " · Last opened"}
            </a>
          ))}
          {day.stops.length ? (
            <ol className="m-0 list-none p-0">
              {day.stops.map((stop, i) => (
                <li key={i} className="relative">
                  {day.sections && (
                    <div className="relative flex h-12 items-center justify-center before:absolute before:inset-y-0 before:w-px before:bg-border">
                      <button
                        disabled={busy}
                        aria-label={"Add stop before " + stop.name}
                        onClick={() => open({ day: d, index: i, action: "add" })}
                        className="relative inline-flex items-center gap-1 rounded-full border border-primary/20 bg-card px-3 py-1.5 text-xs font-semibold text-primary transition-colors hover:bg-secondary"
                      >
                        <Plus className="size-3.5" />
                        Add stop
                      </button>
                    </div>
                  )}
                  <StopCard
                    stop={stop}
                    busy={busy}
                    editable={!!day.sections}
                    toggle={() => void toggle(d, i)}
                    replace={() => open({ day: d, index: i, action: "replace" })}
                  />
                </li>
              ))}
            </ol>
          ) : (
            <p className="text-sm text-muted-foreground">No stops listed for this day.</p>
          )}
        </div>
      ))}

      {target && (
        <StopEditor
          target={target}
          plan={itinerary}
          busy={busy}
          close={() => setTarget(undefined)}
          save={(next) => commit(async () => next)}
        />
      )}
      {itinerary.outro ? (
        <p className="px-1 text-sm text-muted-foreground">{itinerary.outro}</p>
      ) : null}
    </div>
  );
}
