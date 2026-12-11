import { useState } from "react";
import { api, rupees, when } from "../api";
import { useApp } from "../state";
import { Img, Message, useApi } from "../ui";

export function CompareCard({ product, quantity = 0, onAdd }) {
  return (
    <article className="card compare">
      <div className="compare-head">
        <Img src={product.image_url} alt={product.name} />
        <div>
          <h3>{product.name}</h3>
          <p className="muted">
            {product.best_price === null ? "Unavailable everywhere" : `Best ${rupees(product.best_price)}`}
            {product.savings > 0 && ` · save up to ${rupees(product.savings)}`}
          </p>
          <button className="secondary" onClick={onAdd}>
            {quantity ? `In basket (${quantity}) +1` : "Add to basket"}
          </button>
        </div>
      </div>
      <div className="scroll">
        <table>
          <thead><tr><th>Platform</th><th>Price</th><th>Discount</th><th>Availability</th><th>Delivery</th><th>Updated</th></tr></thead>
          <tbody>
            {product.offers.map((o) => (
              <tr key={o.platform} className={o.lowest ? "lowest" : ""}>
                <td>{o.platform_name}{o.lowest && <span className="tag delivered">Lowest</span>}</td>
                <td><b>{rupees(o.price)}</b>{o.mrp > o.price && <s> {rupees(o.mrp)}</s>}</td>
                <td>{o.discount_percent ? `${o.discount_percent}% off` : "—"}</td>
                <td>{o.available ? "In stock" : <span className="bad">Out of stock</span>}</td>
                <td>{o.eta_minutes} min · {rupees(o.delivery_fee)} fee</td>
                <td className="muted">{when(o.updated_at)}{o.stale && " (stale)"}{o.source === "sample" && " · sample"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </article>
  );
}

function Basket() {
  const { basket, setBasketQuantity } = useApp();
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  if (!basket.length) return null;

  const run = () =>
    api("/compare/basket", { method: "POST", body: { items: basket.map((b) => ({ catalog_product_id: b.id, quantity: b.quantity })) } })
      .then((data) => { setResult(data); setError(""); })
      .catch((e) => setError(e.message));
  const change = (item, quantity) => { setResult(null); setBasketQuantity(item, quantity); };

  return (
    <section className="card">
      <h2>Basket comparison</h2>
      {basket.map((b) => (
        <div className="row" key={b.id}>
          <span className="grow">{b.name}</span>
          <button className="secondary" aria-label={`Less ${b.name}`} onClick={() => change(b, b.quantity - 1)}>−</button>
          <span>{b.quantity}</span>
          <button className="secondary" aria-label={`More ${b.name}`} onClick={() => change(b, b.quantity + 1)}>+</button>
        </div>
      ))}
      <button onClick={run}>Compare total with delivery</button>
      <Message error={error} />
      {result && (
        <div className="scroll">
          <table>
            <thead><tr><th>Platform</th><th>Items</th><th>Delivery</th><th>Total</th><th>Time</th></tr></thead>
            <tbody>
              {result.platforms.map((p) => (
                <tr key={p.platform} className={p.platform === result.best_platform ? "lowest" : ""}>
                  <td>{p.platform_name}{!p.complete && <div className="bad">Missing: {p.missing.join(", ")}</div>}</td>
                  <td>{rupees(p.subtotal)}</td><td>{rupees(p.delivery_fee)}</td><td><b>{rupees(p.total)}</b></td><td>{p.eta_minutes} min</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

export default function Compare() {
  const empty = { q: "", platform: "", min_price: "", max_price: "", in_stock: false, sort: "price_asc" };
  const [form, setForm] = useState(empty);
  const [applied, setApplied] = useState(empty);
  const { basket, setBasketQuantity } = useApp();
  const platforms = useApi("/compare/platforms");

  const params = new URLSearchParams();
  Object.entries(applied).forEach(([k, v]) => v !== "" && v !== false && params.set(k, v));
  const { data, error } = useApi(`/compare?${params}`);

  const set = (key) => (e) => {
    const value = e.target.type === "checkbox" ? e.target.checked : e.target.value;
    const next = { ...form, [key]: value };
    setForm(next);
    if (key === "sort" || key === "platform" || key === "in_stock") setApplied(next);
  };

  return (
    <>
      <h1>Compare grocery prices</h1>
      <form className="filters" onSubmit={(e) => { e.preventDefault(); setApplied(form); }}>
        <input className="grow" placeholder='Search, e.g. "milk under 40"' aria-label="Search" value={form.q} onChange={set("q")} />
        <select aria-label="Platform" value={form.platform} onChange={set("platform")}>
          <option value="">All platforms</option>
          {platforms.data?.map((p) => <option key={p.code} value={p.code}>{p.name}</option>)}
        </select>
        <input type="number" min="0" placeholder="Min ₹" aria-label="Minimum price" value={form.min_price} onChange={set("min_price")} />
        <input type="number" min="0" placeholder="Max ₹" aria-label="Maximum price" value={form.max_price} onChange={set("max_price")} />
        <select aria-label="Sort" value={form.sort} onChange={set("sort")}>
          <option value="price_asc">Price: low to high</option>
          <option value="price_desc">Price: high to low</option>
          <option value="savings">Biggest savings</option>
          <option value="name">Name</option>
        </select>
        <label className="check"><input type="checkbox" checked={form.in_stock} onChange={set("in_stock")} /> In stock</label>
        <button>Search</button>
      </form>
      <Message error={error} />
      <Basket />
      {data?.count === 0 && <p>No products found.</p>}
      {data?.results.map((product) => {
        const quantity = basket.find((b) => b.id === product.id)?.quantity || 0;
        return <CompareCard key={product.id} product={product} quantity={quantity}
                            onAdd={() => setBasketQuantity({ id: product.id, name: product.name }, quantity + 1)} />;
      })}
    </>
  );
}
