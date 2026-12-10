import { afterEach, describe, expect, test, vi } from "vitest";
import {
  ApiError,
  createShopOrder,
  getBenchmarkHistory,
  getEmployeeTree,
  getEtlRuns,
  getHealth,
  getMdxReference,
  getScdHistory,
  getSchemaMetadata,
  getShopCatalog,
  injectBadRecord,
  runBenchmark,
  runOlapQuery,
  triggerEtlRun,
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

  test("triggerEtlRun posts /api/v1/etl/run and surfaces 409 lock conflict as ApiError", async () => {
    const mockFetch = vi
      .fn()
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            run_id: 7,
            run_mode: "INCREMENTAL",
            trigger_source: "UI",
            status: "SUCCESS",
            started_at: "2026-12-10T01:00:00Z",
            finished_at: "2026-12-10T01:00:02Z",
            duration_ms: 2100,
            rows_extracted: 12,
            rows_loaded: 10,
            rows_scd2_versioned: 1,
            rows_rejected: 0,
            error_summary: null,
            steps: [],
            errors: [],
          }),
          { status: 200 }
        )
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ detail: "An ETL run is already in progress" }), {
          status: 409,
        })
      );
    vi.stubGlobal("fetch", mockFetch);

    const res = await triggerEtlRun({ mode: "INCREMENTAL", trigger_source: "UI" });
    expect(res.run_id).toBe(7);
    expect(res.status).toBe("SUCCESS");
    expect(String(mockFetch.mock.calls[0][0])).toContain("/api/v1/etl/run");
    expect(mockFetch.mock.calls[0][1]?.method).toBe("POST");

    await expect(
      triggerEtlRun({ mode: "FULL", trigger_source: "UI" })
    ).rejects.toMatchObject({
      status: 409,
      detail: "An ETL run is already in progress",
    });
  });

  test("getEtlRuns builds ?limit=10&run_id=5 query string and parses EtlRunsResponse", async () => {
    const mockFetch = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          runs: [],
          selected_run_id: 5,
          latest_steps: [],
          errors: [],
          watermarks: [],
        }),
        { status: 200 }
      )
    );
    vi.stubGlobal("fetch", mockFetch);

    const res = await getEtlRuns({ limit: 10, run_id: 5 });
    expect(res.selected_run_id).toBe(5);
    const calledUrl = String(mockFetch.mock.calls[0][0]);
    expect(calledUrl).toContain("/api/v1/etl/runs?");
    expect(calledUrl).toContain("limit=10");
    expect(calledUrl).toContain("run_id=5");
  });

  test("getScdHistory requests /api/v1/etl/scd-history and throws ApiError(404) when absent", async () => {
    const mockFetch = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ detail: "customer id=999 not found in DW" }), {
        status: 404,
      })
    );
    vi.stubGlobal("fetch", mockFetch);

    await expect(getScdHistory("customer", 999)).rejects.toMatchObject({
      status: 404,
      detail: "customer id=999 not found in DW",
    });
    const calledUrl = String(mockFetch.mock.calls[0][0]);
    expect(calledUrl).toContain("/api/v1/etl/scd-history?");
    expect(calledUrl).toContain("entity=customer");
    expect(calledUrl).toContain("id=999");
  });

  test("getSchemaMetadata and runOlapQuery call expected endpoints and return typed payloads", async () => {
    const mockFetch = vi
      .fn()
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            tables: [],
            bus_matrix: [],
            measures: [],
            hierarchies: [],
          }),
          { status: 200 }
        )
      )
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            columns: ["net_sales_vnd"],
            rows: [{ net_sales_vnd: 1000000 }],
            executed_sql: "SELECT 1",
            equivalent_mdx: "SELECT {[Measures].[Net Sales]} ON COLUMNS",
            execution_ms: 5.2,
            source_layer: "mart",
          }),
          { status: 200 }
        )
      );
    vi.stubGlobal("fetch", mockFetch);

    const schema = await getSchemaMetadata();
    expect(schema.tables).toEqual([]);
    expect(String(mockFetch.mock.calls[0][0])).toContain("/api/v1/schema/metadata");

    const olap = await runOlapQuery({
      cube: "sales",
      rows: [],
      columns: [],
      measures: ["net_sales_vnd"],
    });
    expect(olap.source_layer).toBe("mart");
    expect(String(mockFetch.mock.calls[1][0])).toContain("/api/v1/olap/query");
    expect(mockFetch.mock.calls[1][1]?.method).toBe("POST");
  });

  test("getEmployeeTree builds calendar_year query string and returns nodes", async () => {
    const mockFetch = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          nodes: [
            {
              employee_key: 1,
              employee_id: 1,
              employee_code: "EMP-001",
              full_name: "Nguyễn Minh Anh",
              role_title: "CEO",
              manager_key: null,
              depth: 0,
              team_size: 8,
              personal_net_sales_vnd: 0,
              team_net_sales_vnd: 500000000,
              territory_count: 0,
            },
          ],
        }),
        { status: 200 }
      )
    );
    vi.stubGlobal("fetch", mockFetch);

    const res = await getEmployeeTree({ calendar_year: 2025 });
    expect(res.nodes).toHaveLength(1);
    expect(res.nodes[0].role_title).toBe("CEO");
    expect(String(mockFetch.mock.calls[0][0])).toContain(
      "/api/v1/olap/employee-tree?calendar_year=2025"
    );
  });

  test("getMdxReference fetches 10-query Chapter 4 MDX catalog", async () => {
    const mockFetch = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          queries: [
            {
              id: "mdx-01",
              title: "Basic Crossjoin",
              chapter_ref: "Ch. 4",
              concept: "CROSSJOIN",
              description: "Basic slice",
              mdx: "SELECT ... FROM [TechRetailSales]",
            },
          ],
        }),
        { status: 200 }
      )
    );
    vi.stubGlobal("fetch", mockFetch);

    const res = await getMdxReference();
    expect(res.queries).toHaveLength(1);
    expect(String(mockFetch.mock.calls[0][0])).toContain("/api/v1/olap/mdx-reference");
  });

  test("runOlapQuery surfaces 422 validation errors as ApiError", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({ detail: "Filter 'region_name' must contain at least one value" }),
          { status: 422 }
        )
      )
    );

    await expect(
      runOlapQuery({
        cube: "sales",
        rows: ["category_name"],
        columns: [],
        measures: ["net_sales_vnd"],
        filters: { region_name: [] },
      })
    ).rejects.toSatisfy(
      (err: unknown) =>
        err instanceof ApiError &&
        err.status === 422 &&
        err.detail.includes("region_name")
    );
  });

  test("runBenchmark posts scenario_code and returns BenchmarkRunResponse", async () => {
    const mockFetch = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          benchmark_id: 9,
          scenario_code: "BM_SLICE_CHANNEL_CITY",
          query_label: "Q1 2025 WEB Slice",
          description: "Partition pruning",
          chapter_ref: "Ch. 5",
          target_mv: "mart.mv_sales_monthly_category_region",
          dw_sql: "SELECT 1",
          mv_sql: "SELECT 1",
          unoptimized_ms: 110.2,
          indexed_partitioned_ms: 15.4,
          mv_ms: 1.2,
          speedup_factor: 91.83,
          partition_speedup_factor: 7.16,
          scanned_partitions: ["fact_sales_2025"],
          pruning_proof: {
            all_partitions: ["fact_sales_2025"],
            unoptimized_scanned_partitions: ["fact_sales_2025"],
            optimized_scanned_partitions: ["fact_sales_2025"],
            pruned_partitions: [],
            pruning_verified: true,
            optimized_scan_types: ["Bitmap Heap Scan"],
            optimized_indexes_used: ["idx_fact_sales_channel"],
            buffers: {},
            summary: "ok",
          },
          explain_unoptimized: {},
          explain_optimized: {},
          explain_mv: {},
          created_at: "2026-12-10T08:00:00Z",
        }),
        { status: 200 }
      )
    );
    vi.stubGlobal("fetch", mockFetch);

    const run = await runBenchmark({ scenario_code: "BM_SLICE_CHANNEL_CITY" });
    expect(run.benchmark_id).toBe(9);
    expect(run.scanned_partitions).toEqual(["fact_sales_2025"]);
    expect(String(mockFetch.mock.calls[0][0])).toContain("/api/v1/benchmark/run");
    expect(mockFetch.mock.calls[0][1]?.method).toBe("POST");
  });

  test("getBenchmarkHistory passes ?limit=20 and returns scenarios and runs", async () => {
    const mockFetch = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          scenarios: [{ scenario_code: "BM_SLICE_CHANNEL_CITY", query_label: "Q1", description: "", chapter_ref: "Ch. 5", target_mv: "mart.mv_sales_monthly_category_region" }],
          runs: [],
        }),
        { status: 200 }
      )
    );
    vi.stubGlobal("fetch", mockFetch);

    const history = await getBenchmarkHistory(20);
    expect(history.scenarios).toHaveLength(1);
    expect(history.runs).toEqual([]);
    expect(String(mockFetch.mock.calls[0][0])).toContain("/api/v1/benchmark/history?limit=20");
  });
});
