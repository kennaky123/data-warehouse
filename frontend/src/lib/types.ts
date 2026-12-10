export type CurrencyCode = "VND" | "USD" | "EUR";
export type ChannelCode = "WEB" | "MOBILE" | "B2B_PORTAL" | "POS";
export type OrderStatus = "PENDING" | "PAID" | "SHIPPED" | "COMPLETED";
export type LoyaltyTier = "STANDARD" | "SILVER" | "GOLD" | "PLATINUM";

// --- System ---

export interface HealthResponse {
  status: "ok" | "degraded";
  oltp_ok: boolean;
  dw_ok: boolean;
  fact_sales_count: number;
}

// --- OLAP / MDX / Schema Metadata ---

export interface OlapQueryRequest {
  cube: "sales" | "inventory" | "drill_across";
  rows?: string[];
  columns?: string[];
  measures: string[];
  filters?: Record<string, unknown[]>;
  calendar_mode?: "CALENDAR" | "FISCAL";
  olap_mode?: "STANDARD" | "ROLLUP" | "CUBE" | "GROUPING_SETS" | "WINDOW";
  window_fn?: "NONE" | "RANK" | "MOV_AVG_3M" | "YTD";
  limit?: number;
}

export interface OlapQueryResponse {
  columns: string[];
  rows: Record<string, unknown>[];
  executed_sql: string;
  equivalent_mdx: string;
  execution_ms: number;
  source_layer: "mart" | "dw";
}

export interface EmployeeTreeNode {
  employee_key: number;
  employee_id: number;
  employee_code: string;
  full_name: string;
  role_title: string;
  manager_key: number | null;
  depth: number;
  team_size: number;
  personal_net_sales_vnd: number;
  team_net_sales_vnd: number;
  territory_count: number;
}

export interface EmployeeTreeResponse {
  nodes: EmployeeTreeNode[];
}

export interface MdxReferenceItem {
  id: string;
  title: string;
  chapter_ref: string;
  concept: string;
  description: string;
  mdx: string;
}

export interface MdxReferenceResponse {
  queries: MdxReferenceItem[];
}

export interface SchemaColumnInfo {
  column_name: string;
  data_type: string;
  is_nullable: boolean;
  is_pk: boolean;
  is_fk: boolean;
  references: string | null;
}

export interface SchemaPartitionInfo {
  partition_name: string;
  bound_expr: string;
  row_count: number;
}

export interface SchemaTableInfo {
  schema_name: string;
  table_name: string;
  table_type: "TABLE" | "PARTITIONED_TABLE" | "MATERIALIZED_VIEW";
  role: "FACT" | "DIMENSION" | "BRIDGE" | "MART_MV";
  description: string;
  row_count: number;
  columns: SchemaColumnInfo[];
  partitions: SchemaPartitionInfo[];
}

export interface BusMatrixRow {
  fact_table: string;
  grain: string;
  dimensions: Record<string, string>;
}

export interface SchemaMeasureInfo {
  key: string;
  label: string;
  fact_table: string;
  additivity: "ADDITIVE" | "SEMI_ADDITIVE" | "NON_ADDITIVE";
  formula: string;
  notes: string;
}

export interface SchemaHierarchyInfo {
  hierarchy_type: string;
  dimension: string;
  levels: string;
  chapter_ref: string;
  description: string;
}

export interface SchemaMetadataResponse {
  tables: SchemaTableInfo[];
  bus_matrix: BusMatrixRow[];
  measures: SchemaMeasureInfo[];
  hierarchies: SchemaHierarchyInfo[];
}

// --- Storefront ---

export interface ShopProductItem {
  id: number;
  sku: string;
  name: string;
  brand: string;
  category_name: string;
  subcategory_name: string;
  supplier_name: string;
  list_price_vnd: number;
  unit_cost_vnd: number;
  is_discontinued: boolean;
  stock_on_hand: number;
}

export interface ShopCustomerItem {
  id: number;
  customer_code: string;
  full_name: string;
  email: string;
  phone: string;
  customer_type: "B2C" | "B2B";
  age_group: string | null;
  profession: string | null;
  industry: string | null;
  company_size: string | null;
  customer_segment: string;
  loyalty_tier: string;
  city_name: string;
  province_name: string;
  country_name: string;
}

export interface ShopEmployeeItem {
  id: number;
  employee_code: string;
  full_name: string;
  role_title: string;
  manager_id: number | null;
  assigned_cities: string[];
}

export interface ShopPromotionItem {
  id: number;
  promo_code: string;
  promo_name: string;
  promo_type: string;
  discount_pct: number;
  start_date: string;
  end_date: string;
  is_active: boolean;
}

export interface ShopCatalogResponse {
  categories: string[];
  products: ShopProductItem[];
  customers: ShopCustomerItem[];
  employees: ShopEmployeeItem[];
  promotions: ShopPromotionItem[];
}

export interface CreateOrderItemRequest {
  product_id: number;
  quantity: number;
}

export interface CreateOrderRequest {
  customer_id: number;
  employee_id: number;
  channel_code: ChannelCode;
  currency_code: CurrencyCode;
  items: CreateOrderItemRequest[];
  promotion_ids: number[];
  shipping_city?: string | null;
  shipping_province?: string | null;
  shipping_country?: string | null;
  order_date?: string | null;
  status?: OrderStatus;
}

export interface CreateOrderResponse {
  order_id: number;
  order_no: string;
  status: string;
  currency_code: string;
  exchange_rate_to_vnd: number;
  order_date: string;
  subtotal_orig: number;
  discount_orig: number;
  freight_amount_orig: number;
  total_orig: number;
  line_count: number;
  promotion_count: number;
}

// --- Demo Triggers ---

export interface DemoCustomerSnapshot {
  customer_id: number;
  customer_code: string;
  full_name: string;
  email: string;
  phone: string;
  customer_type: string;
  customer_segment: string;
  loyalty_tier: string;
  city_name: string;
  province_name: string;
  country_name: string;
  updated_at: string;
}

export interface DemoCustomerDwSnapshot {
  customer_key: number;
  customer_id: number;
  full_name: string;
  email: string;
  phone: string;
  customer_segment: string;
  loyalty_tier: string;
  city_name: string;
  province_name: string;
  country_name: string;
  version_num: number;
  is_current: boolean;
  effective_from: string;
  effective_to: string;
}

export interface DemoProductSnapshot {
  product_id: number;
  sku: string;
  name: string;
  brand: string;
  list_price_vnd: number;
  unit_cost_vnd: number;
  is_discontinued: boolean;
  updated_at: string;
}

export interface DemoProductDwSnapshot {
  product_key: number;
  product_id: number;
  sku: string;
  product_name: string;
  list_price_vnd: number;
  unit_cost_vnd: number;
  is_discontinued: boolean;
  version_num: number;
  is_current: boolean;
  effective_from: string;
  effective_to: string;
}

export interface DemoStatusResponse {
  customer_oltp: DemoCustomerSnapshot;
  customer_dw_current: DemoCustomerDwSnapshot | null;
  customer_dw_version_count: number;
  customer_in_sync: boolean;
  product_oltp: DemoProductSnapshot;
  product_dw_current: DemoProductDwSnapshot | null;
  product_dw_version_count: number;
  product_in_sync: boolean;
  bad_city_oltp_count: number;
  error_log_count: number;
}

export interface DemoCustomerUpdateRequest {
  mode: "SCD1" | "SCD2";
  full_name?: string | null;
  phone?: string | null;
  email?: string | null;
  city_name?: string | null;
  province_name?: string | null;
  country_name?: string | null;
  loyalty_tier?: LoyaltyTier | null;
  customer_segment?: string | null;
}

export interface DemoCustomerMutationResponse {
  mode: "SCD1" | "SCD2";
  changed_fields: string[];
  customer: DemoCustomerSnapshot;
}

export interface DemoProductUpdateRequest {
  list_price_vnd?: number | null;
  unit_cost_vnd?: number | null;
  name?: string | null;
  is_discontinued?: boolean | null;
}

export interface DemoProductMutationResponse {
  changed_fields: string[];
  product: DemoProductSnapshot;
}

export interface InjectBadRecordRequest {
  bad_city_name?: string;
  bad_province_name?: string;
}

export interface InjectBadRecordResponse {
  injected_customer_id: number;
  customer_code: string;
  email: string;
  bad_city_name: string;
  bad_province_name: string;
}

// --- ETL & SCD ---

export interface EtlRunRequest {
  mode?: "FULL" | "INCREMENTAL";
  trigger_source?: "UI" | "CLI" | "SCHEDULE";
}

export interface EtlStepLogItem {
  step_log_id: number;
  run_id: number;
  step_name: string;
  bpmn_lane: string;
  task_type: string;
  status: string;
  started_at: string;
  finished_at: string | null;
  duration_ms: number | null;
  input_rows: number;
  output_rows: number;
  rejected_rows: number;
  detail_json: Record<string, unknown>;
}

export interface EtlErrorLogItem {
  error_id: number;
  run_id: number;
  source_name: string;
  natural_key: string;
  error_code: string;
  error_message: string;
  raw_payload: Record<string, unknown>;
  created_at: string;
}

export interface EtlWatermarkItem {
  source_name: string;
  last_extracted_at: string;
  last_run_id: number | null;
}

export interface EtlRunSummary {
  run_id: number;
  run_mode: string;
  trigger_source: string;
  status: string;
  started_at: string;
  finished_at: string | null;
  duration_ms: number | null;
  rows_extracted: number;
  rows_loaded: number;
  rows_scd2_versioned: number;
  rows_rejected: number;
  error_summary: string | null;
}

export interface EtlRunDetailResponse extends EtlRunSummary {
  steps: EtlStepLogItem[];
  errors: EtlErrorLogItem[];
}

export interface EtlRunsResponse {
  runs: EtlRunSummary[];
  selected_run_id: number | null;
  latest_steps: EtlStepLogItem[];
  errors: EtlErrorLogItem[];
  watermarks: EtlWatermarkItem[];
}

export interface ScdVersionItem {
  surrogate_key: number;
  natural_id: number;
  natural_code: string;
  version_num: number;
  is_current: boolean;
  effective_from: string;
  effective_to: string;
  row_hash: string;
  attributes: Record<string, unknown>;
  changed_from_prev: string[];
}

export interface ScdHistoryResponse {
  entity: "customer" | "product";
  natural_id: number;
  natural_code: string;
  display_name: string;
  version_count: number;
  current_version: number | null;
  versions: ScdVersionItem[];
}

// --- Physical Benchmark ---

export interface BenchmarkRunRequest {
  scenario_code: "BM_CAT_REG_MONTH" | "BM_CUST_SEG_QTR" | "BM_SLICE_CHANNEL_CITY";
}

export interface BenchmarkScenarioSummary {
  scenario_code: string;
  query_label: string;
  description: string;
  chapter_ref: string;
  target_mv: string;
}

export interface BenchmarkBufferStats {
  shared_hit: number;
  shared_read: number;
  total_blocks: number;
  temp_read: number;
  temp_written: number;
}

export interface BenchmarkPruningProof {
  all_partitions: string[];
  unoptimized_scanned_partitions: string[];
  optimized_scanned_partitions: string[];
  pruned_partitions: string[];
  pruning_verified: boolean;
  optimized_scan_types: string[];
  optimized_indexes_used: string[];
  buffers: Record<string, BenchmarkBufferStats>;
  summary: string;
}

export interface BenchmarkRunResponse {
  benchmark_id: number;
  scenario_code: string;
  query_label: string;
  description: string;
  chapter_ref: string;
  target_mv: string;
  dw_sql: string;
  mv_sql: string;
  unoptimized_ms: number;
  indexed_partitioned_ms: number;
  mv_ms: number;
  speedup_factor: number;
  partition_speedup_factor: number;
  scanned_partitions: string[];
  pruning_proof: BenchmarkPruningProof;
  explain_unoptimized: Record<string, unknown>;
  explain_optimized: Record<string, unknown>;
  explain_mv: Record<string, unknown>;
  created_at: string;
}

export interface BenchmarkHistoryResponse {
  scenarios: BenchmarkScenarioSummary[];
  runs: BenchmarkRunResponse[];
}
