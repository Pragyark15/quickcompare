import { useState } from "react";
import { api, rupees, when } from "../api";
import { useApp } from "../state";
import { Message, Status, useApi } from "../ui";

const NEXT = { placed: ["accepted", "cancelled"], accepted: ["packed", "cancelled"], packed: ["shipped", "cancelled"], shipped: ["delivered"] };
const BLANK = { name: "", description: "", category_id: "", price: "", quantity: "", image_url: "" };

function Dashboard({ approved }) {
  const categories = useApi("/categories");
  const products = useApi(approved ? "/vendor/products" : null);
  const orders = useApi("/vendor/orders");
  const [form, setForm] = useState(BLANK);
  const [editing, setEditing] = useState(null);
  const [message, setMessage] = useState({});
  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value });

  async function act(work, ok) {
    try {
      await work();
      setMessage({ ok });
      products.reload();
      orders.reload();
      return true;
    } catch (e) {
      setMessage({ error: e.message });
      return false;
    }
  }

  async function save(e) {
    e.preventDefault();
    const body = { ...form, category_id: Number(form.category_id), quantity: Number(form.quantity) };
    const done = await act(
      () => api(editing ? `/vendor/products/${editing}` : "/vendor/products", { method: editing ? "PUT" : "POST", body }),
      editing ? "Product updated" : "Product added",
    );
    if (done) { setForm(BLANK); setEditing(null); }
  }

  const edit = (p) => {
    setEditing(p.id);
    setForm({ name: p.name, description: p.description, category_id: p.category_id, price: p.price, quantity: p.quantity, image_url: p.image_url });
    window.scrollTo(0, 0);
  };
  const earned = (status) => (orders.data || []).filter((o) => o.commission.status === status).reduce((s, o) => s + o.commission.vendor_payout, 0);

  return (
    <>
      <Message {...message} />
      <p className="muted">Payouts — awaiting delivery: {rupees(earned("pending"))} · due: {rupees(earned("eligible"))} · settled: {rupees(earned("settled"))}</p>
      {approved && (<>
      <form className="card stack" onSubmit={save}>
        <h2>{editing ? "Edit product" : "Add product"}</h2>
        <div className="filters">
          <input className="grow" required minLength="2" placeholder="Product name" aria-label="Product name" value={form.name} onChange={set("name")} />
          <select required aria-label="Product category" value={form.category_id} onChange={set("category_id")}>
            <option value="">Category</option>
            {categories.data?.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
          <input required type="number" min="0.01" step="0.01" placeholder="Price ₹" aria-label="Price" value={form.price} onChange={set("price")} />
          <input required type="number" min="0" placeholder="Stock" aria-label="Stock" value={form.quantity} onChange={set("quantity")} />
        </div>
        <input placeholder="Image URL (https://…, optional)" aria-label="Image URL" value={form.image_url} onChange={set("image_url")} />
        <textarea placeholder="Description" aria-label="Description" value={form.description} onChange={set("description")} />
        <div className="row">
          <button>{editing ? "Save changes" : "Add product"}</button>
          {editing && <button type="button" className="secondary" onClick={() => { setEditing(null); setForm(BLANK); }}>Cancel</button>}
        </div>
      </form>

      <h2>My products</h2>
      <div className="scroll card">
        <table>
          <thead><tr><th>Name</th><th>Price</th><th>Stock</th><th></th></tr></thead>
          <tbody>
            {products.data?.map((p) => (
              <tr key={p.id}>
                <td>{p.name}</td><td>{rupees(p.price)}</td><td>{p.quantity}</td>
                <td className="row">
                  <button className="secondary" onClick={() => edit(p)}>Edit</button>
                  <button className="danger" onClick={() => window.confirm(`Delete ${p.name}?`) && act(() => api(`/vendor/products/${p.id}`, { method: "DELETE" }), "Product deleted")}>Delete</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      </>)}

      <h2>Customer orders</h2>
      {orders.data?.length === 0 && <p>No orders yet.</p>}
      {orders.data?.map((o) => (
        <section className="card" key={o.id}>
          <h3>Order #{o.order_id} · {rupees(o.subtotal)} <Status value={o.status} /></h3>
          <p className="muted">{when(o.created_at)} · {o.customer.name}, {o.customer.phone}, {o.customer.address}</p>
          <ul>{o.items.map((i) => <li key={i.product_id}>{i.name} × {i.quantity}</li>)}</ul>
          <p className="muted">Commission {o.commission.percent}% = {rupees(o.commission.amount)} · your payout {rupees(o.commission.vendor_payout)} ({o.commission.status})</p>
          <div className="row">
            {NEXT[o.status]?.map((status) => (
              <button key={status} className={status === "cancelled" ? "danger" : ""}
                      onClick={() => act(() => api(`/vendor/orders/${o.id}`, { method: "PATCH", body: { status } }), `Order marked ${status}`)}>
                Mark {status}
              </button>
            ))}
          </div>
        </section>
      ))}
    </>
  );
}

export default function Vendor() {
  const { user } = useApp();
  const { store_name, status } = user.vendor;
  return (
    <>
      <h1>{store_name} <Status value={status} /></h1>
      {status !== "approved" && <p>An administrator must approve your store before you can add products.</p>}
      {status !== "pending" && <Dashboard approved={status === "approved"} />}
    </>
  );
}
