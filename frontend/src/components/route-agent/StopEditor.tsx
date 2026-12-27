import { useEffect, useMemo, useRef, useState } from "react";
import { ArrowRight, Check, Clock3, Loader2, MapPin, Search, X } from "lucide-react";
import { Drawer, DrawerContent, DrawerTitle, DrawerDescription } from "@/components/ui/drawer";
import { Sheet, SheetContent, SheetTitle, SheetDescription } from "@/components/ui/sheet";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useIsMobile } from "@/hooks/use-mobile";
import { cn } from "@/lib/utils";
import type { Itinerary, StopKind } from "@/lib/itinerary";
import { sendChat, type Place } from "@/lib/route-agent-api";
import { StopMap } from "./StopMap";

export type Target = { day: number; index: number; action: "add" | "replace" };
const categories = {
  LUNCH: "Food",
  FUEL: "Fuel",
  WASHROOM: "Washrooms",
  OPTIONAL: "Sights",
  LODGING: "Hotels",
  OVERNIGHT: "Hotels",
  ARRIVAL: "Arrival",
};
const filters: StopKind[] = ["LUNCH", "FUEL", "WASHROOM", "OPTIONAL", "LODGING"];
type Preview = { plan: Itinerary; delta: number; place: Place };

export function StopEditor({
  plan,
  target,
  close,
  save,
  busy,
}: {
  plan: Itinerary;
  target: Target;
  close: () => void;
  save: (next: Itinerary) => Promise<void>;
  busy: boolean;
}) {
  const { day, index, action } = target;
  const current = plan.days[day]!.stops[index]!;
  const adding = action === "add";
  const mobile = useIsMobile();
  const [kind, setKind] = useState<StopKind>(adding ? "LUNCH" : current.kind);
  const [query, setQuery] = useState("");
  const [places, setPlaces] = useState<Place[]>([]);
  const [loading, setLoading] = useState(true);
  const [lookupError, setLookupError] = useState(false);
  const [calculating, setCalculating] = useState(false);
  const [error, setError] = useState("");
  const [preview, setPreview] = useState<Preview>();
  const [times, setTimes] = useState<Record<string, number>>({});
  const [candidate, setCandidate] = useState<Place>();
  const request = useRef<AbortController | null>(null);
  const search = query.trim();
  const matches = useMemo(
    () => places.filter((p) => p.name.toLowerCase().includes(search.toLowerCase())),
    [places, search],
  );
  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setLookupError(false);
    setPlaces([]);
    const timer = setTimeout(() => {
      sendChat({
        message: "Nearby stops",
        conversationId: "",
        signal: controller.signal,
        revision: { plan, day, index, kind, action: "suggest", name: "" },
      })
        .then((data) => {
          if (!controller.signal.aborted) setPlaces(data.places ?? []);
        })
        .catch(() => {
          if (!controller.signal.aborted) setLookupError(true);
        })
        .finally(() => {
          if (!controller.signal.aborted) setLoading(false);
        });
    }, 180);
    return () => {
      clearTimeout(timer);
      controller.abort();
      request.current?.abort();
    };
  }, [plan, day, index, kind]);
  function reset() {
    request.current?.abort();
    setPreview(undefined);
    setError("");
    setCalculating(false);
    setCandidate(undefined);
  }
  async function choose(place?: Place) {
    if (busy || (!place && !search)) return;
    reset();
    const controller = new AbortController();
    request.current = controller;
    setCandidate(place);
    setCalculating(true);
    try {
      const data = await sendChat({
        message: "Preview stop",
        conversationId: "",
        signal: controller.signal,
        revision: {
          plan,
          ...target,
          kind,
          ...(place ? { place } : {}),
          name: place?.name ?? search,
        },
      });
      if (controller.signal.aborted) return;
      const updated = data.itinerary;
      const stop = updated?.days[day]?.stops[index];
      if (!updated || !stop || stop.lat == null || stop.lon == null || data.delta == null)
        throw new Error("Route preview unavailable. Check the server version.");
      const selected = { name: stop.name, lat: stop.lat, lon: stop.lon };
      setTimes((previous) => ({ ...previous, [selected.lat + "," + selected.lon]: data.delta! }));
      setCandidate(selected);
      setPreview({ plan: updated, delta: data.delta, place: selected });
    } catch (e) {
      if (!controller.signal.aborted)
        setError(e instanceof Error ? e.message : "Could not preview that stop.");
    } finally {
      if (!controller.signal.aborted) setCalculating(false);
    }
  }
  const title = adding
    ? "Add a stop"
    : "Replace " + (current.kind === "OVERNIGHT" ? "overnight stay" : "stop");
  const context =
    "Day " + plan.days[day]!.index + " · " + (adding ? "Before " : "Replacing ") + current.name;
  const header = (
    <div className="border-b px-5 py-4 pr-12">
      <p className="mb-1 text-[11px] font-semibold uppercase tracking-widest text-primary">
        Trip editor
      </p>
      {mobile ? (
        <>
          <DrawerTitle className="font-display text-2xl">{title}</DrawerTitle>
          <DrawerDescription>{context}</DrawerDescription>
          <button
            aria-label="Close"
            className="absolute top-5 right-4 rounded-full bg-secondary p-2"
            onClick={close}
            disabled={busy}
          >
            <X className="size-4" />
          </button>
        </>
      ) : (
        <>
          <SheetTitle className="font-display text-2xl">{title}</SheetTitle>
          <SheetDescription>{context}</SheetDescription>
        </>
      )}
    </div>
  );
  const body = (
    <>
      {header}
      <div className="min-h-0 flex-1 space-y-4 overflow-y-auto overscroll-contain px-5 py-4">
        <form
          className="flex gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            if (search) void choose(matches.length === 1 ? matches[0] : undefined);
          }}
        >
          <Input
            aria-label="Search for a place"
            className="h-11 rounded-xl bg-card"
            maxLength={180}
            disabled={busy}
            value={query}
            placeholder="Place name or latitude, longitude"
            onChange={(e) => {
              reset();
              setQuery(e.target.value);
            }}
          />
          <Button
            aria-label="Search"
            disabled={!search || busy || calculating}
            className="size-11 rounded-xl"
            type="submit"
          >
            <Search />
          </Button>
        </form>
        {adding && (
          <div className="flex flex-wrap gap-1.5" aria-label="Stop category">
            {filters.map((k) => (
              <button
                key={k}
                disabled={busy}
                aria-pressed={kind === k}
                onClick={() => {
                  if (k !== kind) {
                    reset();
                    setKind(k);
                    setQuery("");
                  }
                }}
                className={cn(
                  "rounded-full border px-3 py-2 text-xs font-medium",
                  kind === k
                    ? "bg-primary text-primary-foreground border-primary"
                    : "bg-card hover:bg-secondary",
                )}
              >
                {categories[k]}
              </button>
            ))}
          </div>
        )}
        <div data-vaul-no-drag="">
          <StopMap
            day={preview?.plan.days[day] ?? plan.days[day]!}
            anchor={current}
            places={matches}
            selected={candidate}
            pick={choose}
          />
        </div>
        <p className="text-xs text-muted-foreground">
          Select a marker or tap the map to drop a pin.
        </p>
        <div className="flex items-center justify-between">
          <h4 className="font-display text-lg font-semibold">
            {search ? "Matching places" : "Nearby " + categories[kind].toLowerCase()}
          </h4>
          <span className="text-xs text-muted-foreground">Within 10 km</span>
        </div>
        {loading ? (
          <p role="status" className="text-sm">
            Finding nearby stops…
          </p>
        ) : matches.length === 0 ? (
          <p className="text-sm text-muted-foreground">
            {lookupError ? "Nearby search unavailable." : "No nearby matches."} Search by name or
            choose a point on the map.
          </p>
        ) : (
          <div className="space-y-2">
            {matches.map((p) => {
              const delta = times[p.lat + "," + p.lon];
              const active = p.lat === candidate?.lat && p.lon === candidate?.lon;
              return (
                <button
                  key={p.lat + "," + p.lon}
                  disabled={busy}
                  aria-pressed={active}
                  onClick={() => void choose(p)}
                  className={cn(
                    "flex w-full items-center gap-3 rounded-2xl border bg-card p-3 text-left hover:border-primary/50",
                    active && "border-primary bg-secondary",
                  )}
                >
                  <span className="rounded-full bg-secondary p-2 text-primary">
                    <MapPin className="size-4" />
                  </span>
                  <span className="min-w-0 flex-1 break-words text-sm font-semibold">
                    {p.name}
                    <span className="block text-xs font-normal text-muted-foreground">
                      {p.distanceM != null
                        ? (p.distanceM < 1000
                            ? p.distanceM + " m"
                            : (p.distanceM / 1000).toFixed(1) + " km") + " away"
                        : p.lat.toFixed(4) + ", " + p.lon.toFixed(4)}
                      {delta != null &&
                        !active &&
                        " · " + (delta > 0 ? "+" : "") + delta + " min driving"}
                    </span>
                  </span>
                  {active ? (
                    <Check className="size-4 text-primary" />
                  ) : (
                    <ArrowRight className="size-4 text-muted-foreground" />
                  )}
                </button>
              );
            })}
          </div>
        )}
      </div>
      <div
        className="space-y-3 border-t bg-card px-5 pt-4 pb-[max(1rem,env(safe-area-inset-bottom))]"
        aria-live="polite"
      >
        {error && (
          <p role="alert" className="text-sm text-destructive">
            {error}
          </p>
        )}
        {calculating && (
          <p className="flex items-center gap-2 text-sm">
            <Loader2 className="size-4 animate-spin" />
            Calculating drive time…
          </p>
        )}
        {preview && (
          <div className="rounded-xl bg-secondary p-3 text-sm">
            <p className="truncate font-semibold">{preview.place.name}</p>
            <p className="flex items-center gap-1.5 text-primary">
              <Clock3 className="size-4" />
              {preview.delta === 0
                ? "Same driving time"
                : Math.abs(preview.delta) +
                  " min " +
                  (preview.delta > 0 ? "more" : "less") +
                  " driving"}{" "}
              · Day {day + 1}
            </p>
          </div>
        )}
        <div className="flex gap-2">
          <Button variant="outline" className="rounded-full" disabled={busy} onClick={close}>
            Cancel
          </Button>
          <Button
            className="flex-1 rounded-full"
            disabled={!preview || busy}
            onClick={() => preview && void save(preview.plan)}
          >
            {busy ? "Saving…" : adding ? "Add stop" : "Replace stop"}
          </Button>
        </div>
      </div>
    </>
  );
  const dismiss = (open: boolean) => {
    if (!open && !busy) close();
  };
  return mobile ? (
    <Drawer open onOpenChange={dismiss} dismissible={!busy} shouldScaleBackground={false}>
      <DrawerContent className="mt-0 h-[92dvh] rounded-t-3xl">{body}</DrawerContent>
    </Drawer>
  ) : (
    <Sheet open onOpenChange={dismiss}>
      <SheetContent className="flex w-full flex-col gap-0 p-0 sm:max-w-[460px]">
        {body}
      </SheetContent>
    </Sheet>
  );
}
