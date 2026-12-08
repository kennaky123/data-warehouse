"""Multi-source BPMN ETL package for TechRetail Data Warehouse."""

from app.etl import audit, dim_loaders, extractors, fact_loaders, orchestrator
from app.etl.audit import (
    EPOCH_WATERMARK,
    create_etl_run,
    finalize_etl_run,
    get_watermark,
    log_step_end,
    log_step_start,
    record_error,
    set_watermark,
)
from app.etl.dim_loaders import (
    BASELINE_EFFECTIVE_FROM,
    CHANNELS,
    EFFECTIVE_TO_MAX,
    compute_customer_row_hash,
    compute_product_row_hash,
    load_customers,
    load_employees_and_bridge,
    load_geography,
    load_product_hierarchy,
    load_static_dims,
    split_territory_weights,
)
from app.etl.extractors import STG_TABLES, extract_all_sources
from app.etl.fact_loaders import (
    MV_TARGETS,
    load_bridge_promotions,
    load_fact_inventory,
    load_fact_sales,
    normalize_promotion_weights,
    refresh_marts,
)
from app.etl.orchestrator import WATERMARK_TABLES, run_etl

__all__ = [
    "BASELINE_EFFECTIVE_FROM",
    "CHANNELS",
    "EFFECTIVE_TO_MAX",
    "EPOCH_WATERMARK",
    "MV_TARGETS",
    "STG_TABLES",
    "WATERMARK_TABLES",
    "audit",
    "compute_customer_row_hash",
    "compute_product_row_hash",
    "create_etl_run",
    "dim_loaders",
    "extract_all_sources",
    "extractors",
    "fact_loaders",
    "finalize_etl_run",
    "get_watermark",
    "load_bridge_promotions",
    "load_customers",
    "load_employees_and_bridge",
    "load_fact_inventory",
    "load_fact_sales",
    "load_geography",
    "load_product_hierarchy",
    "load_static_dims",
    "log_step_end",
    "log_step_start",
    "normalize_promotion_weights",
    "orchestrator",
    "record_error",
    "refresh_marts",
    "run_etl",
    "set_watermark",
    "split_territory_weights",
]
