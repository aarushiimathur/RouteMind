/**
 * Thin client for the existing FastAPI Route Agent backend.
 * The backend owns Gemini, geocoding, OSRM, TomTom and OpenTripMap —
 * no API keys or AI logic live in the frontend.
 */

import { supabase } from "@/integrations/supabase/client";
import { parseReply } from "./itinerary";

export const API_URL = import.meta.env.PROD
  ? "/api"
  : (import.meta.env["VITE_API_URL"] || "http://localhost:8000").replace(/\/+$/, "");

export type Place = { distanceM?: number; name: string; lat: number; lon: number };
export interface ChatResponse {
  places?: Place[];
  delta?: number;
  conversation_id: string;
  reply: string;
  itinerary?: import("./itinerary").Itinerary;
}

export class RouteAgentError extends Error {}

export async function sendChat(params: {
  message: string;
  conversationId: string;
  history?: { role: string; content: string }[];
  progress?: (status: string) => void;
  signal?: AbortSignal;
  revision?: {
    plan: import("./itinerary").Itinerary;
    day: number;
    index: number;
    action: string;
    place?: Place;
    kind?: string;
    name: string;
  };
}): Promise<ChatResponse> {
  const {
    data: { session },
  } = await supabase.auth.getSession();
  const history = params.history?.slice(-30).map(({ role, content }) => {
    const plan = role === "assistant" ? parseReply(content).itinerary : null;
    if (plan)
      content = JSON.stringify({
        route: plan.route,
        days: plan.days.map((day) =>
          day.stops
            .filter((s) => s.selected !== false)
            .map((s) => ({ kind: s.kind, name: s.name, via: s.via })),
        ),
      });
    return { role, content: content.slice(0, 12000) };
  });
  let response: Response;
  try {
    response = await fetch(`${API_URL}/chat`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(session ? { Authorization: "Bearer " + session.access_token } : {}),
      },
      body: JSON.stringify({
        history,
        stream: !!params.progress,
        message: params.message,
        revision: params.revision,
        conversation_id: params.conversationId,
      }),
      signal: params.signal ?? null,
    });
  } catch {
    throw new RouteAgentError(
      `Couldn't reach the Route Agent server at ${API_URL}. Make sure it is running.`,
    );
  }

  let rawBody = "";
  if (response.ok && response.body && response.headers.get("content-type")?.includes("ndjson")) {
    const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
    let pending = "";
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      const lines = (pending + value).split("\n");
      pending = lines.pop()!;
      for (const line of lines) {
        const event = JSON.parse(line);
        if (event.error) throw new RouteAgentError(event.error);
        if (event.status) params.progress?.(event.status);
        else rawBody = line;
      }
    }
  } else rawBody = await response.text();

  if (!response.ok) {
    let detail = rawBody.trim();
    try {
      const parsed = JSON.parse(rawBody) as { detail?: unknown; message?: unknown };
      detail =
        typeof parsed.detail === "string"
          ? parsed.detail
          : typeof parsed.message === "string"
            ? parsed.message
            : detail;
    } catch {
      // Keep the raw response when the backend did not return JSON.
    }

    throw new RouteAgentError(
      detail
        ? `Route Agent error (${response.status}): ${detail}`
        : `Route Agent server returned an error (${response.status}).`,
    );
  }

  let data: Partial<ChatResponse>;
  try {
    data = JSON.parse(rawBody) as Partial<ChatResponse>;
  } catch {
    throw new RouteAgentError("Route Agent returned an invalid response.");
  }
  if (!data || typeof data.reply !== "string") {
    throw new RouteAgentError("The Route Agent server sent an unexpected response.");
  }

  return {
    ...data,
    conversation_id: data.conversation_id ?? params.conversationId,
    reply: data.itinerary ? JSON.stringify({ routeMind: data.itinerary }) : data.reply,
  };
}
