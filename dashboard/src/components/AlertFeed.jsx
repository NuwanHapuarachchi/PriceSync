export default function AlertFeed({ alerts }) {
  if (!alerts.length) return <p>No active alerts.</p>;

  return (
    <ul>
      {alerts.map((alert) => (
        <li key={alert.id}>
          <strong>{alert.alert_type}</strong> — {alert.domain} (
          {alert.competitor_price != null ? `$${alert.competitor_price}` : "n/a"})
        </li>
      ))}
    </ul>
  );
}
