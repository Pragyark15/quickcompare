import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";
import { useApp } from "../state";
import { Message } from "../ui";

export default function Auth() {
  const [mode, setMode] = useState("login");
  const [form, setForm] = useState({ name: "", email: "", password: "", role: "customer", store_name: "" });
  const [error, setError] = useState("");
  const { login } = useApp();
  const navigate = useNavigate();
  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value });

  async function submit(e) {
    e.preventDefault();
    const { name, email, password, role, store_name } = form;
    const body = mode === "login" ? { email, password } : { name, email, password, role, ...(role === "vendor" && { store_name }) };
    try {
      const { token, user } = await api(`/auth/${mode}`, { method: "POST", body });
      login(token, user);
      navigate({ admin: "/admin", vendor: "/vendor", customer: "/shop" }[user.role]);
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <form className="card narrow stack" onSubmit={submit}>
      <h1>{mode === "login" ? "Log in" : "Create account"}</h1>
      {mode === "register" && (
        <>
          <label>Account type
            <select value={form.role} onChange={set("role")}><option value="customer">Customer</option><option value="vendor">Seller / Vendor</option></select>
          </label>
          <label>Name<input required minLength="2" value={form.name} onChange={set("name")} /></label>
          {form.role === "vendor" && <label>Store name<input required minLength="2" value={form.store_name} onChange={set("store_name")} /></label>}
        </>
      )}
      <label>Email<input required type="email" value={form.email} onChange={set("email")} /></label>
      <label>Password<input required type="password" minLength={mode === "register" ? 8 : 1} value={form.password} onChange={set("password")} /></label>
      <Message error={error} />
      <button>{mode === "login" ? "Log in" : "Register"}</button>
      <button type="button" className="link" onClick={() => { setMode(mode === "login" ? "register" : "login"); setError(""); }}>
        {mode === "login" ? "Create a customer or vendor account" : "I already have an account"}
      </button>
    </form>
  );
}
