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

_NO_HISTORY = lambda opp_ids: pd.DataFrame()

def test_build_base_candidates_shapes_output(tmp_path):
    data, fresh = gsc.build_base_candidates(out_root=tmp_path, live_pull=_fake_pull, history_pull=_NO_HISTORY)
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
    gsc.build_base_candidates(out_root=tmp_path, live_pull=_fake_pull, history_pull=_NO_HISTORY)
    def _raise(): raise RuntimeError("no VPN")
    data, fresh = gsc.build_base_candidates(out_root=tmp_path, live_pull=_raise, history_pull=_NO_HISTORY)
    assert fresh is False
    assert data['meta']['data'] == 'cached'
    assert data['meta']['candidates_total'] == 1

def test_get_base_candidates_reuses_recent_cache_without_live_pull(tmp_path):
    calls_made = {"n": 0}
    def _pull():
        calls_made["n"] += 1
        return _fake_pull()
    gsc.get_base_candidates(out_root=tmp_path, live_pull=_pull, history_pull=_NO_HISTORY)
    assert calls_made["n"] == 1
    def _should_not_run():
        calls_made["n"] += 100
        return _fake_pull()
    data, fresh = gsc.get_base_candidates(out_root=tmp_path, live_pull=_should_not_run, history_pull=_NO_HISTORY, max_cache_age_seconds=1800)
    assert calls_made["n"] == 1
    assert fresh is True
    assert data['meta']['data'] == 'reused (same run)'

def test_get_base_candidates_force_live_ignores_cache(tmp_path):
    calls_made = {"n": 0}
    def _pull():
        calls_made["n"] += 1
        return _fake_pull()
    gsc.get_base_candidates(out_root=tmp_path, live_pull=_pull, history_pull=_NO_HISTORY)
    gsc.get_base_candidates(out_root=tmp_path, live_pull=_pull, history_pull=_NO_HISTORY, force_live=True)
    assert calls_made["n"] == 2

def _fake_history(opp_ids):
    return pd.DataFrame([
        {"OpportunityId": "006AAAAAAAAAAAAAAA", "Field": "SA_Next_Steps__c",
         "OldValue": "old text", "NewValue": "newest text",
         "CreatedDate": "2026-07-15", "CreatedById": "005USER1"},
        {"OpportunityId": "006AAAAAAAAAAAAAAA", "Field": "SA_Next_Steps__c",
         "OldValue": None, "NewValue": "old text",
         "CreatedDate": "2026-01-01", "CreatedById": "005USER1"},
        {"OpportunityId": "006AAAAAAAAAAAAAAA", "Field": "Unmapped_Field__c",
         "OldValue": None, "NewValue": "ignored",
         "CreatedDate": "2026-06-01", "CreatedById": "005USER1"},
    ])

def test_build_base_candidates_attaches_notes_history(tmp_path):
    data, _ = gsc.build_base_candidates(out_root=tmp_path, live_pull=_fake_pull,
                                         history_pull=_fake_history)
    notes = data['candidates'][0]['opp_notes']
    assert notes['sa_next_steps_history'] == [
        {"date": "2026-07-15", "changed_by": "005USER1",
         "old_value": "old text", "new_value": "newest text"},
        {"date": "2026-01-01", "changed_by": "005USER1",
         "old_value": None, "new_value": "old text"},
    ]
    assert notes['loss_notes_history'] == []
    assert 'unmapped_field' not in notes

def test_build_base_candidates_caps_history_at_five(tmp_path):
    rows = [{"OpportunityId": "006AAAAAAAAAAAAAAA", "Field": "NextStep",
              "OldValue": None, "NewValue": f"v{i}",
              "CreatedDate": f"2026-01-{i:02d}", "CreatedById": "005USER1"} for i in range(1, 8)]
    def _many(opp_ids):
        return pd.DataFrame(rows)
    data, _ = gsc.build_base_candidates(out_root=tmp_path, live_pull=_fake_pull, history_pull=_many)
    assert len(data['candidates'][0]['opp_notes']['next_step_history']) == 5
    assert data['candidates'][0]['opp_notes']['next_step_history'][0]['new_value'] == 'v7'

def test_build_base_candidates_continues_when_history_pull_fails(tmp_path):
    def _raise(opp_ids):
        raise RuntimeError("history query failed")
    data, fresh = gsc.build_base_candidates(out_root=tmp_path, live_pull=_fake_pull, history_pull=_raise)
    assert fresh is True
    assert data['candidates'][0]['opp_notes']['sa_next_steps_history'] == []
