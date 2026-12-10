import { afterEach, describe, expect, test, vi } from "vitest";
import {
  ApiError,
  createShopOrder,
  getHealth,
  getShopCatalog,
  injectBadRecord,
  updateDemoCustomer,
} from "../api";

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("api client", () => {
  test("getShopCatalog builds query string and returns typed catalog", async () => {
    const mockFetch = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          categories: ["Laptop"],
          products: [],
          customers: [],
          employees: [],
          promotions: [],
        }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      )
    );
    vi.stubGlobal("fetch", mockFetch);

    const res = await getShopCatalog({ category: "Laptop", search: "X1" });
    expect(res.categories).toEqual(["Laptop"]);
    const calledUrl = String(mockFetch.mock.calls[0][0]);
    expect(calledUrl).toContain("/api/v1/shop/catalog?");
    expect(calledUrl).toContain("category=Laptop");
    expect(calledUrl).toContain("search=X1");
  });

  test("request surfaces FastAPI string detail and Pydantic 422 array detail in ApiError", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValueOnce(
        new Response(JSON.stringify({ detail: "Insufficient stock" }), { status: 409 })
      )
    );
    await expect(
      createShopOrder({
        customer_id: 1,
        employee_id: 1,
        channel_code: "WEB",
        currency_code: "VND",
        items: [{ product_id: 1, quantity: 1 }],
        promotion_ids: [],
      })
    ).rejects.toMatchObject({ status: 409, detail: "Insufficient stock" });

    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            detail: [{ loc: ["body", "items"], msg: "List should have at least 1 item" }],
          }),
          { status: 422 }
        )
      )
    );
    await expect(getShopCatalog()).rejects.toMatchObject({
      status: 422,
      detail: "body.items: List should have at least 1 item",
    });
  });

  test("getHealth parses 503 degraded payload instead of throwing", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({ status: "degraded", oltp_ok: true, dw_ok: false, fact_sales_count: 0 }),
          { status: 503 }
        )
      )
    );
    const health = await getHealth();
    expect(health.status).toBe("degraded");
    expect(health.dw_ok).toBe(false);
  });

  test("createShopOrder posts JSON payload and parses 201 CreateOrderResponse", async () => {
    const mockFetch = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          order_id: 42,
          order_no: "ORD-20261210-ABCD1234",
          status: "PAID",
          currency_code: "USD",
          exchange_rate_to_vnd: 25200,
          order_date: "2026-12-08T10:00:00Z",
          subtotal_orig: 1000,
          discount_orig: 100,
          freight_amount_orig: 12,
          total_orig: 912,
          line_count: 1,
          promotion_count: 2,
        }),
        { status: 201 }
      )
    );
    vi.stubGlobal("fetch", mockFetch);

    const created = await createShopOrder({
      customer_id: 1,
      employee_id: 2,
      channel_code: "WEB",
      currency_code: "USD",
      items: [{ product_id: 1, quantity: 1 }],
      promotion_ids: [1, 2],
    });
    expect(created.order_no).toBe("ORD-20261210-ABCD1234");
    expect(mockFetch.mock.calls[0][1]?.method).toBe("POST");
  });

  test("demo triggers send strict SCD1/SCD2 PATCH and optional-body inject-bad-record POST", async () => {
    const mockFetch = vi
      .fn()
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({ mode: "SCD2", changed_fields: ["city_name"], customer: { customer_id: 1 } }),
          { status: 200 }
        )
      )
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            injected_customer_id: 99,
            customer_code: "BAD-1234",
            email: "bad@techretail.local",
            bad_city_name: "Atlantis City",
            bad_province_name: "Atlantis Province",
          }),
          { status: 200 }
        )
      );
    vi.stubGlobal("fetch", mockFetch);

    await updateDemoCustomer(1, { mode: "SCD2", city_name: "Đà Nẵng" });
    expect(mockFetch.mock.calls[0][1]?.method).toBe("PATCH");
    expect(mockFetch.mock.calls[0][1]?.body).toBe(JSON.stringify({ mode: "SCD2", city_name: "Đà Nẵng" }));

    const injected = await injectBadRecord();
    expect(injected.bad_city_name).toBe("Atlantis City");
    expect(mockFetch.mock.calls[1][1]?.method).toBe("POST");
  });
});
