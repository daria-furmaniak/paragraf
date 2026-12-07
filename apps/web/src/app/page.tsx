import { Suspense } from "react";
import { connection } from "next/server";

type Health =
  | { status: "ok"; db: string; pgvector: string }
  | { status: "error"; message: string };

const UNREACHABLE = "API is unreachable";

async function getHealth(): Promise<Health> {
  const apiUrl = process.env.API_URL ?? "http://localhost:3001";
  try {
    const res = await fetch(`${apiUrl}/health`, { cache: "no-store" });
    const body = await res.json();
    if (!res.ok) {
      return {
        status: "error",
        message: body?.message?.message ?? `HTTP ${res.status}`,
      };
    }
    return body;
  } catch {
    return { status: "error", message: UNREACHABLE };
  }
}

function Row({ label, ok, detail }: { label: string; ok: boolean; detail?: string }) {
  return (
    <li className="flex items-center justify-between rounded-lg border px-4 py-3">
      <span className="font-medium">{label}</span>
      <span className={ok ? "text-green-700" : "text-red-700"}>
        {ok ? "OK" : "Error"}
        {detail ? ` · ${detail}` : ""}
      </span>
    </li>
  );
}

async function SystemStatus() {
  // Render on every request: this status must never come from a cache.
  await connection();
  const health = await getHealth();
  const ok = health.status === "ok";
  const apiUp = ok || health.message !== UNREACHABLE;

  return (
    <>
      <ul className="space-y-2">
        <Row label="API" ok={apiUp} />
        <Row label="Database" ok={ok} />
        <Row label="pgvector" ok={ok} detail={ok ? health.pgvector : undefined} />
      </ul>
      {!ok && <p className="mt-4 text-sm text-red-700">{health.message}</p>}
    </>
  );
}

export default function Home() {
  return (
    <main className="mx-auto max-w-md p-8">
      <h1 className="mb-2 text-2xl font-semibold">Paragraf</h1>
      <p className="mb-6 text-sm text-gray-600">System status</p>
      <Suspense fallback={<p className="text-sm text-gray-600">Checking…</p>}>
        <SystemStatus />
      </Suspense>
    </main>
  );
}
