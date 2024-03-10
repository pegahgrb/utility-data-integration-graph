from pathlib import Path

import pandas as pd


BASE_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = BASE_DIR / "data" / "raw"
OUTPUT_DIR = BASE_DIR / "output"


def normalize_text(value: str) -> str:
    cleaned = str(value).strip().upper()
    for token in ["-", "_", " "]:
        cleaned = cleaned.replace(token, "")
    return cleaned


def standardize_site(value: str) -> str:
    cleaned = normalize_text(value)
    cleaned = cleaned.replace("S01", "SITE01")
    cleaned = cleaned.replace("S02", "SITE02")
    cleaned = cleaned.replace("S03", "SITE03")
    return cleaned


def load_sources() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    assets = pd.read_csv(RAW_DIR / "assets.csv")
    inspections = pd.read_csv(RAW_DIR / "inspections.csv")
    work_orders = pd.read_csv(RAW_DIR / "work_orders.csv")
    outages = pd.read_csv(RAW_DIR / "outages.csv")
    return assets, inspections, work_orders, outages


def prepare_assets(assets: pd.DataFrame) -> pd.DataFrame:
    assets = assets.copy()
    assets["asset_match_key"] = assets["asset_id"].map(normalize_text)
    assets["asset_name_key"] = assets["asset_name"].map(normalize_text)
    assets["site_key"] = assets["site_code"].map(standardize_site)
    return assets


def match_asset(reference: str, asset_lookup: pd.DataFrame) -> str | None:
    ref_key = normalize_text(reference)
    direct_match = asset_lookup.loc[asset_lookup["asset_match_key"] == ref_key, "asset_id"]
    if not direct_match.empty:
        return str(direct_match.iloc[0])

    name_match = asset_lookup.loc[asset_lookup["asset_name_key"] == ref_key, "asset_id"]
    if not name_match.empty:
        return str(name_match.iloc[0])

    return None


def link_events(
    df: pd.DataFrame,
    asset_col: str,
    site_col: str,
    asset_lookup: pd.DataFrame,
    source_name: str,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    linked = df.copy()
    linked["matched_asset_id"] = linked[asset_col].apply(lambda x: match_asset(x, asset_lookup))
    linked["site_key"] = linked[site_col].map(standardize_site)

    linked["match_status"] = linked.apply(
        lambda row: "matched"
        if pd.notna(row["matched_asset_id"])
        else "unmatched",
        axis=1,
    )

    issues = linked[linked["match_status"] == "unmatched"].copy()
    if not issues.empty:
        issues["issue_type"] = "unresolved_asset_reference"
        issues["source_table"] = source_name
        issues["source_reference"] = issues[asset_col]
        issues = issues[["source_table", "issue_type", "source_reference", site_col]]
        issues = issues.rename(columns={site_col: "site_reference"})

    return linked, issues


def build_asset_master(assets: pd.DataFrame) -> pd.DataFrame:
    asset_master = assets[
        [
            "asset_id",
            "asset_name",
            "asset_type",
            "site_code",
            "installation_date",
            "status",
            "manufacturer",
        ]
    ].copy()
    return asset_master


def build_risk_summary(
    asset_master: pd.DataFrame,
    inspections: pd.DataFrame,
    work_orders: pd.DataFrame,
    outages: pd.DataFrame,
) -> pd.DataFrame:
    issue_counts = (
        inspections[inspections["issue_flag"] == "Y"]
        .groupby("matched_asset_id")
        .size()
        .rename("inspection_issue_count")
    )
    outage_counts = outages.groupby("matched_asset_id").size().rename("outage_count")
    critical_work = (
        work_orders[work_orders["priority"].isin(["High", "Critical"])]
        .groupby("matched_asset_id")
        .size()
        .rename("high_priority_work_order_count")
    )

    summary = asset_master.copy()
    summary = summary.merge(issue_counts, left_on="asset_id", right_index=True, how="left")
    summary = summary.merge(outage_counts, left_on="asset_id", right_index=True, how="left")
    summary = summary.merge(critical_work, left_on="asset_id", right_index=True, how="left")

    summary[[
        "inspection_issue_count",
        "outage_count",
        "high_priority_work_order_count",
    ]] = summary[[
        "inspection_issue_count",
        "outage_count",
        "high_priority_work_order_count",
    ]].fillna(0)

    summary["risk_score"] = (
        summary["inspection_issue_count"] * 2
        + summary["outage_count"] * 3
        + summary["high_priority_work_order_count"] * 2
    )

    summary["risk_level"] = pd.cut(
        summary["risk_score"],
        bins=[-1, 1, 4, 100],
        labels=["Low", "Medium", "High"],
    )

    summary = summary.sort_values(["risk_score", "asset_name"], ascending=[False, True])
    return summary


def build_graph_outputs(
    asset_master: pd.DataFrame,
    inspections: pd.DataFrame,
    work_orders: pd.DataFrame,
    outages: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    asset_nodes = pd.DataFrame(
        {
            "node_id": asset_master["asset_id"],
            "node_type": "Asset",
            "label": asset_master["asset_name"],
        }
    )

    inspection_nodes = pd.DataFrame(
        {
            "node_id": inspections["inspection_id"],
            "node_type": "Inspection",
            "label": inspections["inspection_id"],
        }
    )
    work_order_nodes = pd.DataFrame(
        {
            "node_id": work_orders["work_order_id"],
            "node_type": "WorkOrder",
            "label": work_orders["work_order_id"],
        }
    )
    outage_nodes = pd.DataFrame(
        {
            "node_id": outages["outage_id"],
            "node_type": "Outage",
            "label": outages["outage_id"],
        }
    )

    nodes = pd.concat([asset_nodes, inspection_nodes, work_order_nodes, outage_nodes], ignore_index=True)

    inspection_edges = inspections[pd.notna(inspections["matched_asset_id"])][["inspection_id", "matched_asset_id"]].copy()
    inspection_edges["edge_type"] = "INSPECTED_ASSET"
    inspection_edges = inspection_edges.rename(columns={"inspection_id": "source_id", "matched_asset_id": "target_id"})

    work_order_edges = work_orders[pd.notna(work_orders["matched_asset_id"])][["work_order_id", "matched_asset_id"]].copy()
    work_order_edges["edge_type"] = "MAINTAINS_ASSET"
    work_order_edges = work_order_edges.rename(columns={"work_order_id": "source_id", "matched_asset_id": "target_id"})

    outage_edges = outages[pd.notna(outages["matched_asset_id"])][["outage_id", "matched_asset_id"]].copy()
    outage_edges["edge_type"] = "IMPACTED_ASSET"
    outage_edges = outage_edges.rename(columns={"outage_id": "source_id", "matched_asset_id": "target_id"})

    edges = pd.concat([inspection_edges, work_order_edges, outage_edges], ignore_index=True)
    return nodes, edges


def save_outputs(
    asset_master: pd.DataFrame,
    inspections: pd.DataFrame,
    work_orders: pd.DataFrame,
    outages: pd.DataFrame,
    issues: pd.DataFrame,
    risk_summary: pd.DataFrame,
    nodes: pd.DataFrame,
    edges: pd.DataFrame,
) -> None:
    OUTPUT_DIR.mkdir(exist_ok=True)
    asset_master.to_csv(OUTPUT_DIR / "asset_master.csv", index=False)
    inspections.to_csv(OUTPUT_DIR / "inspection_links.csv", index=False)
    work_orders.to_csv(OUTPUT_DIR / "work_order_links.csv", index=False)
    outages.to_csv(OUTPUT_DIR / "outage_links.csv", index=False)
    issues.to_csv(OUTPUT_DIR / "data_quality_issues.csv", index=False)
    risk_summary.to_csv(OUTPUT_DIR / "asset_risk_summary.csv", index=False)
    nodes.to_csv(OUTPUT_DIR / "graph_nodes.csv", index=False)
    edges.to_csv(OUTPUT_DIR / "graph_edges.csv", index=False)


def print_summary(risk_summary: pd.DataFrame, issues: pd.DataFrame, edges: pd.DataFrame) -> None:
    print("Utility integration pipeline completed successfully.")
    print(f"Assets integrated: {len(risk_summary)}")
    print(f"Data quality issues: {len(issues)}")
    print(f"Graph edges created: {len(edges)}")
    print()
    print("Top risk assets:")
    print(risk_summary[["asset_id", "asset_name", "risk_score", "risk_level"]].head().to_string(index=False))


def main() -> None:
    assets, inspections, work_orders, outages = load_sources()
    assets_prepared = prepare_assets(assets)

    inspections_linked, inspection_issues = link_events(
        inspections,
        asset_col="asset_ref",
        site_col="site_ref",
        asset_lookup=assets_prepared,
        source_name="inspections",
    )
    work_orders_linked, work_order_issues = link_events(
        work_orders,
        asset_col="asset_reference",
        site_col="asset_reference",
        asset_lookup=assets_prepared,
        source_name="work_orders",
    )
    outages_linked, outage_issues = link_events(
        outages,
        asset_col="affected_asset",
        site_col="site_code",
        asset_lookup=assets_prepared,
        source_name="outages",
    )

    issues = pd.concat([inspection_issues, work_order_issues, outage_issues], ignore_index=True)
    asset_master = build_asset_master(assets_prepared)
    risk_summary = build_risk_summary(asset_master, inspections_linked, work_orders_linked, outages_linked)
    nodes, edges = build_graph_outputs(asset_master, inspections_linked, work_orders_linked, outages_linked)

    save_outputs(
        asset_master,
        inspections_linked,
        work_orders_linked,
        outages_linked,
        issues,
        risk_summary,
        nodes,
        edges,
    )
    print_summary(risk_summary, issues, edges)


if __name__ == "__main__":
    main()
