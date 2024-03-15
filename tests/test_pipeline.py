from pathlib import Path
import sys

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.run_pipeline import (  # noqa: E402
    build_asset_master,
    build_graph_outputs,
    build_risk_summary,
    link_events,
    normalize_text,
    prepare_assets,
    standardize_site,
)


def sample_assets() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "asset_id": ["AST-1002", "AST-2001"],
            "asset_name": ["Transformer A2", "Feeder North-1"],
            "asset_type": ["Transformer", "Feeder"],
            "site_code": ["SITE-01", "SITE-02"],
            "installation_date": ["2019-08-02", "2017-03-18"],
            "status": ["Active", "Active"],
            "manufacturer": ["GridTech", "PowerLine"],
        }
    )


def test_normalize_text_removes_separators_and_uppercases() -> None:
    assert normalize_text("ast 1002") == "AST1002"
    assert normalize_text("Feeder-North_1") == "FEEDERNORTH1"


def test_standardize_site_maps_short_codes() -> None:
    assert standardize_site("S-02") == "SITE02"
    assert standardize_site("site-03") == "SITE03"


def test_link_events_matches_inconsistent_asset_reference() -> None:
    assets = prepare_assets(sample_assets())
    inspections = pd.DataFrame(
        {
            "inspection_id": ["INSP-001", "INSP-002"],
            "asset_ref": ["AST 1002", "unknown asset"],
            "site_ref": ["SITE01", "SITE99"],
            "condition_score": [61, 52],
            "issue_flag": ["Y", "Y"],
            "inspector": ["team_alpha", "team_gamma"],
        }
    )

    linked, issues = link_events(
        inspections,
        asset_col="asset_ref",
        site_col="site_ref",
        asset_lookup=assets,
        source_name="inspections",
    )

    matched_asset = linked.loc[linked["inspection_id"] == "INSP-001", "matched_asset_id"].iloc[0]
    unmatched_status = linked.loc[linked["inspection_id"] == "INSP-002", "match_status"].iloc[0]

    assert matched_asset == "AST-1002"
    assert unmatched_status == "unmatched"
    assert len(issues) == 1


def test_build_risk_summary_prioritizes_assets_with_more_events() -> None:
    assets = prepare_assets(sample_assets())
    asset_master = build_asset_master(assets)

    inspections = pd.DataFrame(
        {
            "matched_asset_id": ["AST-1002", "AST-1002", "AST-2001"],
            "issue_flag": ["Y", "Y", "N"],
        }
    )
    work_orders = pd.DataFrame(
        {
            "matched_asset_id": ["AST-1002", "AST-2001"],
            "priority": ["Critical", "Low"],
        }
    )
    outages = pd.DataFrame(
        {
            "matched_asset_id": ["AST-1002", "AST-1002", "AST-2001"],
        }
    )

    summary = build_risk_summary(asset_master, inspections, work_orders, outages)

    top_asset = summary.iloc[0]
    assert top_asset["asset_id"] == "AST-1002"
    assert float(top_asset["risk_score"]) > 0
    assert top_asset["risk_level"] in ["Medium", "High"]


def test_build_graph_outputs_creates_nodes_and_edges() -> None:
    assets = prepare_assets(sample_assets())
    asset_master = build_asset_master(assets)

    inspections = pd.DataFrame(
        {
            "inspection_id": ["INSP-001"],
            "matched_asset_id": ["AST-1002"],
        }
    )
    work_orders = pd.DataFrame(
        {
            "work_order_id": ["WO-100"],
            "matched_asset_id": ["AST-2001"],
        }
    )
    outages = pd.DataFrame(
        {
            "outage_id": ["OUT-001"],
            "matched_asset_id": ["AST-1002"],
        }
    )

    nodes, edges = build_graph_outputs(asset_master, inspections, work_orders, outages)

    assert not nodes.empty
    assert not edges.empty
    assert set(edges["edge_type"]) == {"INSPECTED_ASSET", "MAINTAINS_ASSET", "IMPACTED_ASSET"}


def test_pipeline_outputs_exist_after_run(tmp_path: Path, monkeypatch) -> None:
    from src import run_pipeline

    monkeypatch.setattr(run_pipeline, "OUTPUT_DIR", tmp_path)
    run_pipeline.main()

    expected_files = [
        "asset_master.csv",
        "asset_risk_summary.csv",
        "data_quality_issues.csv",
        "graph_nodes.csv",
        "graph_edges.csv",
        "inspection_links.csv",
        "outage_links.csv",
        "work_order_links.csv",
    ]

    for file_name in expected_files:
        assert (tmp_path / file_name).exists()
