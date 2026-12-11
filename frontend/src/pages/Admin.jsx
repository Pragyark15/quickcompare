import { useState } from "react";
import { api, rupees, when } from "../api";
import { Message, Status, useApi } from "../ui";

function Vendors({ act }) {
  const { data, reload } = useApi("/admin/vendors");
  const decide = (v, status) => act(() => api(`/admin/vendors/${v.id}`, { method: "PATCH", body: { status } }), `${v.store_name} ${status}`, reload);
  return (
    <div className="scroll card">
      <table>
        <thead><tr><th>Store</th><th>Owner</th><th>Commission</th><th>Status</th><th></th></tr></thead>
        <tbody>
          {data?.map((v) => (
            <tr key={v.id}>
              <td>{v.store_name}</td><td>{v.owner}<div className="muted">{v.email}</div></td><td>{v.commission_percent}%</td><td><Status value={v.status} /></td>
              <td className="row">
                {v.status !== "approved" && <button onClick={() => decide(v, "approved")}>Approve</button>}
                {v.status !== "rejected" && <button className="danger" onClick={() => decide(v, "rejected")}>Reject</button>}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Catalogue({ act }) {
  const categories = useApi("/categories");
  const products = useApi("/admin/products");
  const [name, setName] = useState("");
  return (
    <>
      <section className="card">
        <h2>Categories</h2>
        <form className="filters" onSubmit={(e) => { e.preventDefault(); act(() => api("/admin/categories", { method: "POST", body: { name } }), "Category added", () => { setName(""); categories.reload(); }); }}>
          <input required minLength="2" placeholder="New category" aria-label="New category" value={name} onChange={(e) => setName(e.target.value)} />
          <button>Add category</button>
        </form>
        {categories.data?.map((c) => (
          <div className="row" key={c.id}>
            <span className="grow">{c.name}</span>
            <button className="secondary" onClick={() => { const next = window.prompt("New name", c.name); if (next) act(() => api(`/admin/categories/${c.id}`, { method: "PUT", body: { name: next } }), "Category renamed", () => { categories.reload(); products.reload(); }); }}>Rename</button>
            <button className="danger" onClick={() => act(() => api(`/admin/categories/${c.id}`, { method: "DELETE" }), "Category deleted", categories.reload)}>Delete</button>
          </div>
        ))}
      </section>
      <div className="scroll card">
        <table>
          <thead><tr><th>Product</th><th>Vendor</th><th>Category</th><th>Price</th><th>Stock</th><th></th></tr></thead>
          <tbody>
            {products.data?.map((p) => (
              <tr key={p.id}>
                <td>{p.name}</td><td>{p.vendor}</td><td>{p.category}</td><td>{rupees(p.price)}</td><td>{p.quantity}</td>
                <td><button className={p.is_active ? "danger" : ""} onClick={() => act(() => api(`/admin/products/${p.id}?active=${!p.is_active}`, { method: "PATCH" }), p.is_active ? "Product hidden" : "Product restored", products.reload)}>{p.is_active ? "Hide" : "Restore"}</button></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

function AllOrders({ act }) {
  const { data, reload } = useApi("/admin/orders");
  const total = (field) => (data || []).flatMap((o) => o.vendor_orders).filter((v) => v.commission.status !== "void").reduce((s, v) => s + v.commission[field], 0);
  return (
    <>
      <p className="muted">Platform commission: {rupees(total("amount"))} · Vendor payouts: {rupees(total("vendor_payout"))}</p>
      {data?.length === 0 && <p>No orders yet.</p>}
      {data?.map((o) => (
        <section className="card" key={o.id}>
          <h3>Order #{o.id} · {rupees(o.total)} <Status value={o.status} /></h3>
          <p className="muted">{when(o.created_at)} · {o.vendor_orders[0].customer.name} · payment {o.payment.status} ({o.payment.method})</p>
          {o.vendor_orders.map((v) => (
            <div className="row" key={v.id}>
              <span className="grow">{v.vendor}: {rupees(v.subtotal)} · commission {rupees(v.commission.amount)} · payout {rupees(v.commission.vendor_payout)}</span>
              <Status value={v.status} /><Status value={v.commission.status} />
              {v.commission.status === "eligible" && <button onClick={() => act(() => api(`/admin/settlements/${v.commission.id}`, { method: "POST" }), "Payout settled", reload)}>Settle</button>}
            </div>
          ))}
        </section>
      ))}
    </>
  );
}

function PriceData({ act }) {
  const { data, reload } = useApi("/admin/refresh-runs");
  return (
    <>
      <button onClick={() => act(() => api("/admin/refresh-prices", { method: "POST" }), "Refresh finished — see the log below", reload)}>Refresh prices now</button>
      <div className="scroll card">
        <table>
          <thead><tr><th>Time</th><th>Platform</th><th>Source</th><th>Status</th><th>Listings</th><th>Error</th></tr></thead>
          <tbody>
            {data?.map((r, i) => <tr key={i}><td>{when(r.finished_at)}</td><td>{r.platform}</td><td>{r.source}</td><td>{r.status}</td><td>{r.listings}</td><td className="bad">{r.error}</td></tr>)}
          </tbody>
        </table>
      </div>
    </>
  );
}

const TABS = { Vendors, "Products & categories": Catalogue, "Orders & settlements": AllOrders, "Price data": PriceData };

export default function Admin() {
  const [tab, setTab] = useState("Vendors");
  const [message, setMessage] = useState({});
  const act = async (work, ok, after) => {
    try { await work(); setMessage({ ok }); after?.(); } catch (e) { setMessage({ error: e.message }); }
  };
  const Panel = TABS[tab];
  return (
    <>
      <h1>Admin</h1>
      <div className="filters">
        {Object.keys(TABS).map((name) => <button key={name} className={name === tab ? "" : "secondary"} onClick={() => { setTab(name); setMessage({}); }}>{name}</button>)}
      </div>
      <Message {...message} />
      <Panel act={act} />
    </>
  );
}
