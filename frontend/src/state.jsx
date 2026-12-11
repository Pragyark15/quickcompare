import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, storage } from "./api";

const Context = createContext(null);
export const useApp = () => useContext(Context);

export function AppProvider({ children }) {
  const [user, setUser] = useState(() => storage.get("user", null));
  const [cart, setCart] = useState(() => storage.get("cart", []));
  const [basket, setBasket] = useState(() => storage.get("basket", []));

  useEffect(() => storage.set("cart", cart), [cart]);
  useEffect(() => storage.set("basket", basket), [basket]);

  const login = useCallback((token, account) => {
    storage.set("token", token);
    storage.set("user", account);
    setUser(account);
  }, []);
  const logout = useCallback(() => {
    storage.set("token", null);
    storage.set("user", null);
    setUser(null);
    setCart([]);
  }, []);

  useEffect(() => {
    window.addEventListener("session-expired", logout);
    // vendor approval status can change while logged in
    if (storage.get("token", null)) {
      api("/auth/me").then((me) => { storage.set("user", me); setUser(me); }).catch(() => {});
    }
    return () => window.removeEventListener("session-expired", logout);
  }, [logout]);

  const setQuantity = (list, setList) => (item, quantity) => {
    const rest = list.filter((x) => x.id !== item.id);
    if (quantity <= 0) return setList(rest);
    const next = { ...item, quantity: Math.min(quantity, 50) };
    setList(list.some((x) => x.id === item.id) ? list.map((x) => (x.id === item.id ? next : x)) : [...list, next]);
  };

  const value = {
    user, login, logout,
    cart, setCart, setCartQuantity: setQuantity(cart, setCart),
    basket, setBasketQuantity: setQuantity(basket, setBasket),
  };
  return <Context.Provider value={value}>{children}</Context.Provider>;
}
