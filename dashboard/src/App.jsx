import { useEffect, useState } from "react";
import api from "./api/client";
import AlertFeed from "./components/AlertFeed.jsx";
import SKUTable from "./components/SKUTable.jsx";

export default function App() {
  const [skus, setSkus] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [error, setError] = useState(null);

  useEffect(() => {
    Promise.all([api.get("/skus"), api.get("/alerts")])
      .then(([skuRes, alertRes]) => {
        setSkus(skuRes.data);
        setAlerts(alertRes.data);
      })
      .catch((err) => setError(err.message));
  }, []);

  return (
    <main style={{ padding: "1.5rem", maxWidth: 1200, margin: "0 auto" }}>
      <h1>PriceSync Dashboard</h1>
      {error && <p style={{ color: "#f87171" }}>{error}</p>}
      <div className="card">
        <h2>SKU Overview</h2>
        <SKUTable skus={skus} />
      </div>
      <div className="card">
        <h2>Alerts</h2>
        <AlertFeed alerts={alerts} />
      </div>
    </main>
  );
}
