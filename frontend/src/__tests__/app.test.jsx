import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { api, errorText, rupees } from "../api";
import { CompareCard } from "../pages/Compare";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

const offer = (platform_name, price, extra = {}) => ({
  platform: platform_name.toLowerCase(), platform_name, price, mrp: 35, discount_percent: 9, available: true,
  eta_minutes: 10, delivery_fee: 25, updated_at: "2026-01-01T00:00:00+00:00", stale: false, source: "sample", lowest: false, ...extra,
});

describe("CompareCard", () => {
  const product = {
    id: 1, name: "Amul Milk 500ml", image_url: "", best_price: 32, savings: 2,
    offers: [offer("Zepto", 32, { lowest: true }), offer("Blinkit", 34, { available: false })],
  };

  it("highlights only the lowest offer and shows availability", () => {
    render(<CompareCard product={product} onAdd={() => {}} />);
    expect(screen.getByText("Zepto").closest("tr").className).toBe("lowest");
    expect(screen.getByText("Blinkit").closest("tr").className).toBe("");
    expect(screen.getAllByText("Lowest")).toHaveLength(1);
    expect(screen.getByText("Out of stock")).toBeTruthy();
  });

  it("adds to the basket", () => {
    const onAdd = vi.fn();
    render(<CompareCard product={product} onAdd={onAdd} />);
    fireEvent.click(screen.getByText("Add to basket"));
    expect(onAdd).toHaveBeenCalledOnce();
  });
});

describe("api helpers", () => {
  it("formats rupees the Indian way", () => expect(rupees(125000)).toBe("₹1,25,000"));

  it("turns validation errors into readable text", () => {
    expect(errorText([{ loc: ["body", "phone"], msg: "bad number" }])).toBe("phone: bad number");
  });

  it("throws the server's message on failure", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: false, status: 409, json: async () => ({ detail: "Not enough stock" }) }));
    await expect(api("/orders", { method: "POST", body: {} })).rejects.toThrow("Not enough stock");
  });
});
