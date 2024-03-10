# Utility Data Integration Graph

This repository is a public portfolio reconstruction of a utility data integration project based on the type of work described in my resume. It simulates how heterogeneous infrastructure data from different operational systems can be cleaned, matched, and unified into an analytics-ready model with graph-style outputs.

## Why this project fits my profile

My resume highlights ETL workflows, structured data integration, Python, SQL, and an interest in graph databases and utility data modeling. This project brings those themes together in one realistic case study.

## Project timeline

Portfolio reconstruction of utility data integration work from 2024.

## Business scenario

A utility operator stores information in separate systems:

- an asset registry
- inspection records
- maintenance work orders
- outage events

These systems use inconsistent asset identifiers, naming conventions, and location references. Analysts and operations teams need a unified model to answer questions such as:

- Which assets are associated with repeated outages?
- Which inspections identified issues before failures happened?
- Which sites contain the highest-risk equipment?
- How are assets, events, inspections, and work orders connected?

## What this project does

The pipeline:

- loads multiple raw source files
- standardizes asset and site identifiers
- performs simple record matching across systems
- flags unresolved mappings as data quality issues
- creates integrated relational outputs
- exports node and edge tables for graph-style analysis
- calculates asset risk scores

## Architecture

```mermaid
flowchart LR
    A["assets.csv"] --> E["Python ETL pipeline"]
    B["inspections.csv"] --> E
    C["work_orders.csv"] --> E
    D["outages.csv"] --> E
    E --> F["Standardization and matching"]
    F --> G["Data quality report"]
    F --> H["Integrated asset event model"]
    H --> I["asset_master.csv"]
    H --> J["inspection_links.csv"]
    H --> K["outage_links.csv"]
    H --> L["work_order_links.csv"]
    H --> M["asset_risk_summary.csv"]
    H --> N["graph_nodes.csv"]
    H --> O["graph_edges.csv"]
```

## Project structure

```text
utility-data-integration-graph/
|-- data/
|   `-- raw/
|       |-- assets.csv
|       |-- inspections.csv
|       |-- outages.csv
|       `-- work_orders.csv
|-- docs/
|   `-- project_notes.md
|-- output/
|   |-- asset_master.csv
|   |-- asset_risk_summary.csv
|   |-- data_quality_issues.csv
|   |-- graph_edges.csv
|   |-- graph_nodes.csv
|   |-- inspection_links.csv
|   |-- outage_links.csv
|   `-- work_order_links.csv
|-- src/
|   `-- run_pipeline.py
|-- .gitignore
|-- README.md
`-- requirements.txt
```

## How to run

From this folder:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python src\run_pipeline.py
```

## Outputs

The script generates:

- integrated asset master data
- linked inspection, outage, and work order tables
- a data quality issue file for unresolved mappings
- asset risk scores
- graph nodes and edges for downstream graph analysis

## Skills demonstrated

- ETL and multi-source integration
- data cleaning and entity resolution
- data quality reporting
- utility data modeling
- graph-oriented analytical thinking

## Next improvements

- use fuzzy matching or probabilistic record linkage
- add geospatial site context
- load graph outputs into Neo4j or a graph database
- build a risk dashboard on top of the integrated model

