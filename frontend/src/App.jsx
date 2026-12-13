import { useCallback, useEffect, useState } from "react";
import { fetchHealthStatus } from "./api/client.js";

export function App() {
  // Track three simple UI states: "loading", "connected", or "error".
  const [connectionState, setConnectionState] = useState("loading");
  const [health, setHealth] = useState(null);
  const [errorMessage, setErrorMessage] = useState(null);

  const checkBackend = useCallback(async (signal) => {
    setConnectionState("loading");
    setErrorMessage(null);

    try {
      const data = await fetchHealthStatus(signal);
      setHealth(data);
      setConnectionState("connected");
    } catch (err) {
      // Ignore abort errors caused when React cancels an old request on cleanup.
      if (err instanceof DOMException && err.name === "AbortError") {
        return;
      }
      const message =
        err instanceof Error ? err.message : "Unable to reach Django backend.";
      setErrorMessage(message);
      setHealth(null);
      setConnectionState("error");
    }
  }, []);

  useEffect(() => {
    // AbortController cancels the fetch if the component unmounts before completion.
    const controller = new AbortController();
    checkBackend(controller.signal);
    return () => controller.abort();
  }, [checkBackend]);

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <header className="border-b border-slate-800 bg-slate-900/70">
        <div className="mx-auto flex max-w-5xl items-center justify-between px-6 py-4">
          <div>
            <h1 className="text-xl font-bold tracking-tight text-white">
              StormHaul
            </h1>
            <p className="text-xs text-slate-400">
              Weather-Aware Truck Routing Platform
            </p>
          </div>
          <span className="rounded-full border border-slate-700 bg-slate-800 px-3 py-1 text-xs font-medium text-slate-300">
            Phase 1: System Health Check
          </span>
        </div>
      </header>

      <main className="mx-auto max-w-5xl px-6 py-10">
        <section className="rounded-xl border border-slate-800 bg-slate-900 p-6 shadow-lg">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <h2 className="text-lg font-semibold text-white">
                Backend API Connectivity
              </h2>
              <p className="mt-1 text-sm text-slate-400">
                Verifies live communication between the React frontend and
                Django 5.2 REST API.
              </p>
            </div>

            <button
              type="button"
              onClick={() => checkBackend()}
              className="rounded-lg bg-sky-600 px-4 py-2 text-sm font-medium text-white transition hover:bg-sky-500 disabled:opacity-50"
              disabled={connectionState === "loading"}
            >
              {connectionState === "loading" ? "Checking..." : "Re-check Health"}
            </button>
          </div>

          <div className="mt-6 rounded-lg border border-slate-800 bg-slate-950/70 p-4">
            {connectionState === "loading" && (
              <p className="text-sm text-sky-300">
                Connecting to Django backend (/api/health/)...
              </p>
            )}

            {connectionState === "error" && (
              <div role="alert" className="space-y-1">
                <p className="text-sm font-semibold text-rose-400">
                  Backend Unreachable
                </p>
                <p className="text-sm text-slate-300">{errorMessage}</p>
              </div>
            )}

            {connectionState === "connected" && health && (
              <div className="space-y-4">
                <div className="flex items-center gap-2">
                  <span className="inline-block h-2.5 w-2.5 rounded-full bg-emerald-400" />
                  <span className="text-sm font-semibold text-emerald-300">
                    Connected ({health.status.toUpperCase()})
                  </span>
                </div>

                <dl className="grid gap-3 text-sm sm:grid-cols-3">
                  <div className="rounded-md border border-slate-800 bg-slate-900 p-3">
                    <dt className="text-xs text-slate-400">Service</dt>
                    <dd className="mt-1 font-mono text-slate-100">
                      {health.service}
                    </dd>
                  </div>
                  <div className="rounded-md border border-slate-800 bg-slate-900 p-3">
                    <dt className="text-xs text-slate-400">Django Version</dt>
                    <dd className="mt-1 font-mono text-slate-100">
                      {health.django_version}
                    </dd>
                  </div>
                  <div className="rounded-md border border-slate-800 bg-slate-900 p-3">
                    <dt className="text-xs text-slate-400">Python Version</dt>
                    <dd className="mt-1 font-mono text-slate-100">
                      {health.python_version}
                    </dd>
                  </div>
                </dl>

                <div>
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                    Provider Configuration Status
                  </h3>
                  <ul className="mt-2 grid gap-2 text-sm sm:grid-cols-3">
                    {Object.entries(health.providers).map(([role, info]) => (
                      <li
                        key={role}
                        className="flex items-center justify-between rounded-md border border-slate-800 bg-slate-900 px-3 py-2"
                      >
                        <span className="capitalize text-slate-300">
                          {info.name}
                        </span>
                        <span
                          className={
                            info.configured
                              ? "text-xs font-medium text-emerald-400"
                              : "text-xs font-medium text-amber-400"
                          }
                        >
                          {info.configured ? "Configured" : "Not Set"}
                        </span>
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
            )}
          </div>
        </section>
      </main>
    </div>
  );
}

export default App;
