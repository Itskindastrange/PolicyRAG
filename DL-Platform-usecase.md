**Objective:**
Design and build an automated, end-to-end data pipeline that pulls security alert data from multiple external sources (Elastic/Kibana SIEM and Google SecOps), cleans and standardizes it into a single consistent format, and delivers analytics-ready tables for reporting and dashboards. The pipeline needed to run on a tight schedule, refresh continuously, and stay reliable at scale.

**Challenges / Tasks:**
- Reliably extract data from several third-party APIs in parallel without duplicates or gaps.
- Combine multiple sources that each use different field names and structures into one unified schema.
- Enrich raw records by joining them against reference data from a separate database.
- Make every run idempotent; re-running must never double-count or corrupt existing data.
- Keep the entire flow on a frequent, automated refresh cycle without overloading the sources or the warehouse.
- Provide clean, aggregated views for reporting while keeping the underlying data well-organized and access-controlled.

**Tasks Completed:**
- **Ingestion:** Built containerized jobs (Cloud Run) that pull the latest records from each source API and merge them into a raw storage layer in the data warehouse (BigQuery), the job was incremental, partitioned, and idempotent.
- **Orchestration:** Set up scheduled workflows (Airflow on Cloud Composer) to automatically trigger ingestion and transformation on a recurring cycle, with staggered timing to balance load.
- **Transformation (layered / dbt):**
  - *Bronze/Staging* — deduplicate, cast types, standardize and rename fields, parse nested data.
  - *Silver/Intermediate* — join reference data and normalize all sources to a single common schema.
  - *Gold* — incremental, partitioned fact tables with data-retention policies, ready for analytics.
- **Multi-source unification:** Mapped every source (Elastic/Kibana SIEM and Google SecOps) feed into the same shared model from the ground up, so alerts from different platforms land in one consistent set of tables.
- **Serving layer:** Consolidated the outputs into a clean set of aggregation views on top of the final tables for dashboards and reporting.

**Outcome:**
A fully automated, production data pipeline that moves data from multiple source APIs to clean, analytics-ready tables, reliably, on schedule, and without manual intervention. The layered, multi-source design keeps everything consistent regardless of which platform the data came from, and the aggregation views give stakeholders a single, consistent place to report from.