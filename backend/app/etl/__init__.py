"""Multi-source BPMN ETL package for TechRetail Data Warehouse."""

from app.etl import audit, dim_loaders, extractors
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

__all__ = [
    "BASELINE_EFFECTIVE_FROM",
    "CHANNELS",
    "EFFECTIVE_TO_MAX",
    "EPOCH_WATERMARK",
    "STG_TABLES",
    "audit",
    "compute_customer_row_hash",
    "compute_product_row_hash",
    "create_etl_run",
    "dim_loaders",
    "extract_all_sources",
    "extractors",
    "finalize_etl_run",
    "get_watermark",
    "load_customers",
    "load_employees_and_bridge",
    "load_geography",
    "load_product_hierarchy",
    "load_static_dims",
    "log_step_end",
    "log_step_start",
    "record_error",
    "set_watermark",
    "split_territory_weights",
]
