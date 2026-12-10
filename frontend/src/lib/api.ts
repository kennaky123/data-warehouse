import type {
  BenchmarkHistoryResponse,
  BenchmarkRunRequest,
  BenchmarkRunResponse,
  CreateOrderRequest,
  CreateOrderResponse,
  DemoCustomerMutationResponse,
  DemoCustomerUpdateRequest,
  DemoProductMutationResponse,
  DemoProductUpdateRequest,
  DemoStatusResponse,
  EmployeeTreeResponse,
  EtlRunDetailResponse,
  EtlRunRequest,
  EtlRunsResponse,
  HealthResponse,
  InjectBadRecordRequest,
  InjectBadRecordResponse,
  MdxReferenceResponse,
  OlapQueryRequest,
  OlapQueryResponse,
  ScdHistoryResponse,
  SchemaMetadataResponse,
  ShopCatalogResponse,
} from "./types";

export const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000"
).replace(/\/+$/, "");

export class ApiError extends Error {
  status: number;
  detail: string;
  rawBody?: unknown;

  constructor(status: number, detail: string, rawBody?: unknown) {
    super(detail);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
    this.rawBody = rawBody;
  }
}

function parseErrorDetail(payload: unknown, fallback: string): string {
  if (typeof payload === "string" && payload.trim()) {
    return payload;
  }
  if (payload && typeof payload === "object" && "detail" in payload) {
    const detail = (payload as { detail: unknown }).detail;
    if (typeof detail === "string" && detail.trim()) {
      return detail;
    }
    if (Array.isArray(detail) && detail.length > 0) {
      const messages = detail
        .map((item) => {
          if (typeof item === "string") {
            return item;
          }
          if (item && typeof item === "object") {
            const row = item as { loc?: unknown[]; msg?: string };
            const loc = Array.isArray(row.loc) ? row.loc.join(".") : "";
            const msg = typeof row.msg === "string" ? row.msg : JSON.stringify(item);
            return loc ? `${loc}: ${msg}` : msg;
          }
          return String(item);
        })
        .filter(Boolean);
      if (messages.length > 0) {
        return messages.join("; ");
      }
    }
  }
  return fallback;
}

function buildQueryString(
  params: Record<string, string | number | boolean | undefined | null>
): string {
  const searchParams = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") {
      searchParams.set(key, String(value));
    }
  }
  const qs = searchParams.toString();
  return qs ? `?${qs}` : "";
}

async function readResponseBody(res: Response): Promise<unknown> {
  const text = await res.text();
  if (!text) {
    return null;
  }
  try {
    return JSON.parse(text) as unknown;
  } catch {
    return text;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers);
  if (init?.body !== undefined && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers,
    cache: "no-store",
  });

  const body = await readResponseBody(res);
  if (!res.ok) {
    const fallback = `HTTP ${res.status}${res.statusText ? ` ${res.statusText}` : ""}`;
    throw new ApiError(res.status, parseErrorDetail(body, fallback), body);
  }
  return body as T;
}

export async function getHealth(): Promise<HealthResponse> {
  const res = await fetch(`${API_BASE_URL}/api/v1/health`, {
    cache: "no-store",
  });
  const body = await readResponseBody(res);
  if (res.ok || res.status === 503) {
    if (body && typeof body === "object") {
      return body as HealthResponse;
    }
  }
  const fallback = `HTTP ${res.status}${res.statusText ? ` ${res.statusText}` : ""}`;
  throw new ApiError(res.status, parseErrorDetail(body, fallback), body);
}

export async function getShopCatalog(params?: {
  category?: string;
  search?: string;
  include_discontinued?: boolean;
}): Promise<ShopCatalogResponse> {
  const qs = buildQueryString({
    category: params?.category,
    search: params?.search,
    include_discontinued: params?.include_discontinued,
  });
  return request<ShopCatalogResponse>(`/api/v1/shop/catalog${qs}`);
}

export async function createShopOrder(
  payload: CreateOrderRequest
): Promise<CreateOrderResponse> {
  return request<CreateOrderResponse>("/api/v1/shop/orders", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function getDemoStatus(params?: {
  customer_id?: number;
  product_id?: number;
}): Promise<DemoStatusResponse> {
  const qs = buildQueryString({
    customer_id: params?.customer_id,
    product_id: params?.product_id,
  });
  return request<DemoStatusResponse>(`/api/v1/demo/status${qs}`);
}

export async function updateDemoCustomer(
  customerId: number,
  payload: DemoCustomerUpdateRequest
): Promise<DemoCustomerMutationResponse> {
  return request<DemoCustomerMutationResponse>(
    `/api/v1/demo/customers/${customerId}`,
    {
      method: "PATCH",
      body: JSON.stringify(payload),
    }
  );
}

export async function updateDemoProduct(
  productId: number,
  payload: DemoProductUpdateRequest
): Promise<DemoProductMutationResponse> {
  return request<DemoProductMutationResponse>(
    `/api/v1/demo/products/${productId}`,
    {
      method: "PATCH",
      body: JSON.stringify(payload),
    }
  );
}

export async function injectBadRecord(
  payload?: InjectBadRecordRequest
): Promise<InjectBadRecordResponse> {
  return request<InjectBadRecordResponse>("/api/v1/demo/inject-bad-record", {
    method: "POST",
    body: payload ? JSON.stringify(payload) : undefined,
  });
}

export async function triggerEtlRun(
  payload?: EtlRunRequest
): Promise<EtlRunDetailResponse> {
  return request<EtlRunDetailResponse>("/api/v1/etl/run", {
    method: "POST",
    body: payload ? JSON.stringify(payload) : undefined,
  });
}

export async function getEtlRuns(params?: {
  limit?: number;
  run_id?: number;
}): Promise<EtlRunsResponse> {
  const qs = buildQueryString({
    limit: params?.limit,
    run_id: params?.run_id,
  });
  return request<EtlRunsResponse>(`/api/v1/etl/runs${qs}`);
}

export async function getScdHistory(
  entity: "customer" | "product",
  id: number
): Promise<ScdHistoryResponse> {
  const qs = buildQueryString({ entity, id });
  return request<ScdHistoryResponse>(`/api/v1/etl/scd-history${qs}`);
}

export async function runOlapQuery(
  payload: OlapQueryRequest
): Promise<OlapQueryResponse> {
  return request<OlapQueryResponse>("/api/v1/olap/query", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function getEmployeeTree(params?: {
  manager_key?: number;
  calendar_year?: number;
}): Promise<EmployeeTreeResponse> {
  const qs = buildQueryString({
    manager_key: params?.manager_key,
    calendar_year: params?.calendar_year,
  });
  return request<EmployeeTreeResponse>(`/api/v1/olap/employee-tree${qs}`);
}

export async function getMdxReference(): Promise<MdxReferenceResponse> {
  return request<MdxReferenceResponse>("/api/v1/olap/mdx-reference");
}

export async function getSchemaMetadata(): Promise<SchemaMetadataResponse> {
  return request<SchemaMetadataResponse>("/api/v1/schema/metadata");
}

export async function runBenchmark(
  payload: BenchmarkRunRequest
): Promise<BenchmarkRunResponse> {
  return request<BenchmarkRunResponse>("/api/v1/benchmark/run", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function getBenchmarkHistory(
  limit?: number
): Promise<BenchmarkHistoryResponse> {
  const qs = buildQueryString({ limit });
  return request<BenchmarkHistoryResponse>(`/api/v1/benchmark/history${qs}`);
}
