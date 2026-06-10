export default function SKUTable({ skus }) {
  if (!skus.length) return <p>No SKUs yet. Upload via POST /api/v1/skus.</p>;

  return (
    <table style={{ width: "100%", borderCollapse: "collapse" }}>
      <thead>
        <tr>
          <th align="left">SKU</th>
          <th align="left">Product</th>
          <th align="left">Competitors</th>
        </tr>
      </thead>
      <tbody>
        {skus.map((sku) => (
          <tr key={sku.sku_id}>
            <td>{sku.internal_sku}</td>
            <td>{sku.product_name || "—"}</td>
            <td>
              {sku.competitors?.map((c) => (
                <div key={c.url}>
                  {c.domain}: {c.price != null ? `$${c.price}` : "pending"}
                </div>
              ))}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
