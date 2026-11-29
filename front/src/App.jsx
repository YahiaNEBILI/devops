import { useEffect, useState } from "react";

export default function App() {
  const [services, setServices] = useState([]);
  const [info, setInfo] = useState(null);
  const [seen, setSeen] = useState({});
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  async function refresh() {
    try {
      const [s, i] = await Promise.all([
        fetch("/api/services").then((r) => r.json()),
        fetch("/api/info").then((r) => r.json()),
      ]);
      setServices(s.services);
      setInfo(i);
      setSeen((prev) => ({ ...prev, [i.instance]: (prev[i.instance] || 0) + 1 }));
      setError(null);
    } catch {
      setError("API injoignable");
    }
  }

  useEffect(() => {
    refresh();
    const id = setInterval(refresh, 5000);
    return () => clearInterval(id);
  }, []);

  async function simulateLoad() {
    setBusy(true);
    await Promise.allSettled(
      Array.from({ length: 20 }, () => fetch("/api/compute?n=30"))
    );
    setBusy(false);
  }

  return (
    <main>
      <h1>DevOps Monitoring Platform</h1>
      {error && <p className="error">{error}</p>}

      <section>
        <h2>Services surveillés</h2>
        <table>
          <thead>
            <tr><th>Service</th><th>Statut</th><th>Latence</th><th>Détail</th></tr>
          </thead>
          <tbody>
            {services.map((s) => (
              <tr key={s.name}>
                <td>{s.name}</td>
                <td className={s.up ? "up" : "down"}>{s.up ? "UP" : "DOWN"}</td>
                <td>{s.latency_ms} ms</td>
                <td>{s.detail}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <section>
        <h2>Instance qui répond</h2>
        {info && (
          <p>
            <code>{info.instance}</code> · version {info.version} · uptime{" "}
            {Math.round(info.uptime_seconds)} s
          </p>
        )}
        <p>Instances vues depuis l'ouverture de la page :</p>
        <ul>
          {Object.entries(seen).map(([id, n]) => (
            <li key={id}><code>{id}</code> : {n} réponses</li>
          ))}
        </ul>
        <button onClick={simulateLoad} disabled={busy}>
          {busy ? "Charge en cours..." : "Simuler de la charge (20 requêtes CPU)"}
        </button>
      </section>
    </main>
  );
}