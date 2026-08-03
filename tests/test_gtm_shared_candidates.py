import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))
import pandas as pd
import gtm_shared_candidates as gsc

def _fake_pull():
    calls = pd.DataFrame([{
        "call_review_id": "cr1", "call_time": "2026-07-01 10:00:00", "opp_id": "006AAAAAAAAAAAAAAA",
        "review_page_url": "https://x/1", "summary": "Customer said they'll decide later.",
        "owner_email": "ae@x.com", "owner_name": "Jane AE",
    }])
    opps = pd.DataFrame([{
        "Opportunity_Id": "006AAAAAAAAAAAAAAA", "AccountId": "001", "Account_Name": "Acme Co",
        "Stage": "4 - Technical Evaluation", "CreatedDate": "2026-01-01", "CloseDate": "2026-09-15",
        "NACV_live": 1000.0, "Total_NACV": 50000.0, "Deal_Type": "Expansion", "Segment": "Tier 1",
        "Source": "Sales Sourced", "RegionFamily": "AMS", "Stage_Age": 50, "Last_Snapshot": "2026-07-01",
        "NextStep": "Follow up", "Next_Steps_History": "Added by Jane on 2026-07-01 - Follow up",
        "Next_Steps_Last_Updated": "2026-07-01", "SA_Next_Steps": None, "Manager_Notes": None,
        "AE_Notes": None, "Competitive_Environment_Notes": None, "Opp_Description": None,
        "Loss_Notes": None, "Technical_Win_Loss_Comments": None,
    }])
    return calls, opps

def test_build_base_candidates_shapes_output(tmp_path):
    data, fresh = gsc.build_base_candidates(out_root=tmp_path, live_pull=_fake_pull)
    assert fresh is True
    assert data['meta']['candidates_total'] == 1
    c = data['candidates'][0]
    assert c['opportunity_id'] == "006AAAAAAAAAAAAAAA"
    assert c['geo'] == "AMS"
    assert c['nacv'] == 50000.0
    assert c['opp_notes']['loss_notes'] is None
    assert c['opp_notes']['next_steps_log'][0]['text'] == "Follow up"
    assert (tmp_path / "data" / "shared" / "gtm_candidates.json").exists()

def test_build_base_candidates_falls_back_to_cache_on_failure(tmp_path):
    gsc.build_base_candidates(out_root=tmp_path, live_pull=_fake_pull)
    def _raise(): raise RuntimeError("no VPN")
    data, fresh = gsc.build_base_candidates(out_root=tmp_path, live_pull=_raise)
    assert fresh is False
    assert data['meta']['data'] == 'cached'
    assert data['meta']['candidates_total'] == 1

def test_get_base_candidates_reuses_recent_cache_without_live_pull(tmp_path):
    calls_made = {"n": 0}
    def _pull():
        calls_made["n"] += 1
        return _fake_pull()
    gsc.get_base_candidates(out_root=tmp_path, live_pull=_pull)
    assert calls_made["n"] == 1
    def _should_not_run():
        calls_made["n"] += 100
        return _fake_pull()
    data, fresh = gsc.get_base_candidates(out_root=tmp_path, live_pull=_should_not_run, max_cache_age_seconds=1800)
    assert calls_made["n"] == 1
    assert fresh is True
    assert data['meta']['data'] == 'reused (same run)'

def test_get_base_candidates_force_live_ignores_cache(tmp_path):
    calls_made = {"n": 0}
    def _pull():
        calls_made["n"] += 1
        return _fake_pull()
    gsc.get_base_candidates(out_root=tmp_path, live_pull=_pull)
    gsc.get_base_candidates(out_root=tmp_path, live_pull=_pull, force_live=True)
    assert calls_made["n"] == 2
