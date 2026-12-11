import { Link, Navigate, NavLink, Route, Routes } from "react-router-dom";
import Admin from "./pages/Admin";
import Auth from "./pages/Auth";
import Compare from "./pages/Compare";
import { Cart, Orders, ProductDetail, Products } from "./pages/Shop";
import Vendor from "./pages/Vendor";
import { useApp } from "./state";

// Hides pages in the UI. Real access control is enforced by the API.
function Only({ role, children }) {
  const { user } = useApp();
  return user?.role === role ? children : <Navigate to="/login" replace />;
}

export default function App() {
  const { user, logout, cart } = useApp();
  const count = cart.reduce((sum, c) => sum + c.quantity, 0);
  return (
    <>
      <header>
        <Link to="/" className="brand">QuickCompare</Link>
        <nav>
          <NavLink to="/" end>Compare</NavLink>
          <NavLink to="/shop">Shop</NavLink>
          {(!user || user.role === "customer") && <NavLink to="/cart">Cart ({count})</NavLink>}
          {user?.role === "customer" && <NavLink to="/orders">Orders</NavLink>}
          {user?.role === "vendor" && <NavLink to="/vendor">Vendor</NavLink>}
          {user?.role === "admin" && <NavLink to="/admin">Admin</NavLink>}
          {user ? <button className="link" onClick={logout}>Log out ({user.name})</button> : <NavLink to="/login">Log in</NavLink>}
        </nav>
      </header>
      <main>
        <Routes>
          <Route path="/" element={<Compare />} />
          <Route path="/shop" element={<Products />} />
          <Route path="/shop/:id" element={<ProductDetail />} />
          <Route path="/cart" element={<Cart />} />
          <Route path="/login" element={<Auth />} />
          <Route path="/orders" element={<Only role="customer"><Orders /></Only>} />
          <Route path="/vendor" element={<Only role="vendor"><Vendor /></Only>} />
          <Route path="/admin" element={<Only role="admin"><Admin /></Only>} />
          <Route path="*" element={<p>Page not found.</p>} />
        </Routes>
      </main>
    </>
  );
}
