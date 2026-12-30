/**
 * Volitelný Cloudflare Worker edge proxy / ingest (Free: 100 000 req/den = 0 Kč).
 * Přidá kód země z `request.cf.country` BEZ ukládání IP adresy uživatele a přepošle
 * anonymní bez-cookie ping na Azure Functions / backend ingest endpoint.
 *
 * Env binding:
 *   UPSTREAM_COLLECT_URL = "https://<tvoje-azure-function>.azurewebsites.net/api/collect"
 */
export default {
  async fetch(request, env) {
    const cors = {
      "Access-Control-Allow-Origin": env.ALLOWED_ORIGIN || "*",
      "Access-Control-Allow-Methods": "POST, OPTIONS",
      "Access-Control-Allow-Headers": "Content-Type",
      "Cache-Control": "no-store",
    };

    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: cors });
    }

    if (request.method !== "POST") {
      return new Response(JSON.stringify({ error: "Method Not Allowed" }), {
        status: 405,
        headers: { ...cors, "Content-Type": "application/json" },
      });
    }

    const body = await request.text();
    const country = request.cf && request.cf.country ? String(request.cf.country) : "";

    const upstream = await fetch(env.UPSTREAM_COLLECT_URL, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(country ? { "CF-IPCountry": country } : {}),
      },
      body,
    });

    return new Response(await upstream.text(), {
      status: upstream.status,
      headers: { ...cors, "Content-Type": "application/json" },
    });
  },
};
