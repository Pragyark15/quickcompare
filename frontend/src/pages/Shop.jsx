import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, rupees, when } from "../api";
import { useApp } from "../state";
import { Img, Message, Status, useApi } from "../ui";

function AddButton({ product }) {
  const { cart, setCartQuantity, user } = useApp();
  const quantity = cart.find((c) => c.id === product.id)?.quantity || 0;
  if (user && user.role !== "customer") return null;
  if (product.quantity === 0) return <span className="bad">Out of stock</span>;
  return (
    <button disabled={quantity >= product.quantity}
            onClick={() => setCartQuantity({ id: product.id, name: product.name, price: product.price, vendor: product.vendor }, quantity + 1)}>
      {quantity ? `In cart (${quantity}) +1` : "Add to cart"}
    </button>
  );
}

export function Products() {
  const [q, setQ] = useState("");
  const [category, setCategory] = useState("");
  const [sort, setSort] = useState("name");
  const categories = useApi("/categories");
  const params = new URLSearchParams({ q, sort, ...(category && { category_id: category }) });
  const { data, error } = useApi(`/products?${params}`);
  return (
    <>
      <h1>Marketplace</h1>
      <div className="filters">
        <input className="grow" placeholder="Search products" aria-label="Search products" value={q} onChange={(e) => setQ(e.target.value)} />
        <select aria-label="Category" value={category} onChange={(e) => setCategory(e.target.value)}>
          <option value="">All categories</option>
          {categories.data?.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
        </select>
        <select aria-label="Sort products" value={sort} onChange={(e) => setSort(e.target.value)}>
          <option value="name">Name</option><option value="price_asc">Price: low to high</option><option value="price_desc">Price: high to low</option>
        </select>
      </div>
      <Message error={error} />
      {data?.length === 0 && <p>No products found.</p>}
      <div className="grid">
        {data?.map((p) => (
          <article className="card" key={p.id}>
            <Img src={p.image_url} alt={p.name} />
            <h3><Link to={`/shop/${p.id}`}>{p.name}</Link></h3>
            <p className="muted">{p.vendor} · {p.category}</p>
            <p><b>{rupees(p.price)}</b></p>
            <AddButton product={p} />
          </article>
        ))}
      </div>
    </>
  );
}

export function ProductDetail() {
  const { id } = useParams();
  const { data: p, error } = useApi(`/products/${id}`);
  if (!p) return <Message error={error} />;
  return (
    <article className="card narrow">
      <Img src={p.image_url} alt={p.name} />
      <h1>{p.name}</h1>
      <p>{p.description}</p>
      <p className="muted">Sold by {p.vendor} · {p.category} · {p.quantity} in stock</p>
      <p><b>{rupees(p.price)}</b></p>
      <AddButton product={p} /> <Link to="/shop">Back to shop</Link>
    </article>
  );
}

export function Cart() {
  const { cart, setCart, setCartQuantity, user } = useApp();
  const navigate = useNavigate();
  const [form, setForm] = useState({ address: "", phone: "", payment_method: "cod" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value });
  const total = cart.reduce((sum, c) => sum + c.price * c.quantity, 0);
  const vendors = [...new Set(cart.map((c) => c.vendor))];

  async function checkout(e) {
    e.preventDefault();
    setBusy(true);
    try {
      await api("/orders", { method: "POST", body: { ...form, items: cart.map((c) => ({ product_id: c.id, quantity: c.quantity })) } });
      setCart([]);
      navigate("/orders");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  if (!cart.length) return <><h1>Cart</h1><p>Your cart is empty. <Link to="/shop">Browse products</Link></p></>;
  return (
    <>
      <h1>Cart and checkout</h1>
      {vendors.map((vendor) => (
        <section className="card" key={vendor}>
          <h3>{vendor}</h3>
          {cart.filter((c) => c.vendor === vendor).map((c) => (
            <div className="row" key={c.id}>
              <span className="grow">{c.name} · {rupees(c.price)}</span>
              <button className="secondary" aria-label={`Less ${c.name}`} onClick={() => setCartQuantity(c, c.quantity - 1)}>−</button>
              <span>{c.quantity}</span>
              <button className="secondary" aria-label={`More ${c.name}`} onClick={() => setCartQuantity(c, c.quantity + 1)}>+</button>
              <b>{rupees(c.price * c.quantity)}</b>
            </div>
          ))}
        </section>
      ))}
      <h2>Total {rupees(total)}</h2>
      {vendors.length > 1 && <p className="muted">This order will be split into {vendors.length} vendor shipments.</p>}
      {user?.role !== "customer" ? (
        <p><Link to="/login">Log in as a customer</Link> to check out.</p>
      ) : (
        <form className="card narrow stack" onSubmit={checkout}>
          <label>Delivery address<textarea required minLength="10" value={form.address} onChange={set("address")} /></label>
          <label>Mobile number<input required pattern="[6-9][0-9]{9}" title="10-digit Indian mobile number" value={form.phone} onChange={set("phone")} /></label>
          <label>Payment
            <select value={form.payment_method} onChange={set("payment_method")}>
              <option value="cod">Cash on delivery</option>
              <option value="mock_online">Online (demo, no real money)</option>
            </select>
          </label>
          <Message error={error} />
          <button disabled={busy}>{busy ? "Placing…" : "Place order"}</button>
        </form>
      )}
    </>
  );
}

export function Orders() {
  const { data, error } = useApi("/orders");
  return (
    <>
      <h1>Order history</h1>
      <Message error={error} />
      {data?.length === 0 && <p>No orders yet.</p>}
      {data?.map((o) => (
        <section className="card" key={o.id}>
          <h3>Order #{o.id} · {rupees(o.total)} <Status value={o.status} /></h3>
          <p className="muted">
            {when(o.created_at)} · {o.payment.method === "cod" ? "Cash on delivery" : "Online (demo)"}: {o.payment.status}
            {o.payment.refunded > 0 && ` · refunded ${rupees(o.payment.refunded)}`}
          </p>
          {o.vendor_orders.map((v) => (
            <div key={v.id}>
              <p><b>{v.vendor}</b> <Status value={v.status} /></p>
              <ul>{v.items.map((i) => <li key={i.product_id}>{i.name} × {i.quantity} — {rupees(i.unit_price * i.quantity)}</li>)}</ul>
            </div>
          ))}
        </section>
      ))}
    </>
  );
}
