\set ON_ERROR_STOP on

CREATE DATABASE techretail_oltp;
CREATE DATABASE techretail_dw;

\connect techretail_oltp
\i /sql/oltp_init.sql

\connect techretail_dw
\i /sql/dw_init.sql
