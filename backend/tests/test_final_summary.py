import pytest

from scripts.summarize_final_models import human_review, november_results, read_review_rows


def test_tue_missing_attack_stays_in_the_target_denominator():
    result = november_results("tue")
    run = result["runs"]["glm-5.3_v2-dosv1_alert"]

    assert result["counts"]["alerts"] == 44
    assert run["reply_rows"] == 43
    assert run["missing_target_ids"] == ["A0028"]
    assert run["recorded_reply_failures"] == []
    assert run["scores"]["accuracy"]["all"]["n"] == 43
    assert run["target_scores"]["accuracy"]["all"]["n"] == 44
    assert run["target_scores"]["accuracy"]["all"]["k"] == 2
    paired = result["prompt_ablation"]["glm-5.3"]["paired_attack_scores_v2_dosv1_vs_v2"]
    assert paired["all"]["n"] == 43


def test_midterm_replication_adds_hcrl_and_still_tracks_the_missing_false_alarm():
    result = november_results("midterm100")
    glm = result["runs"]["glm-5.3_v2-dosv1_alert"]
    paired = result["prompt_ablation"]["glm-5.3"]["paired_attack_scores_v2_dosv1_vs_v2"]

    assert glm["reply_rows"] == 99
    assert glm["missing_target_ids"] == ["A0093"]
    assert glm["target_scores"]["false_alarms_called_benign"]["n"] == 11
    assert paired["all"]["n"] == 89
    assert (paired["hcrl"]["b_correct"], paired["hcrl"]["a_correct"]) == (61, 68)


def test_human_review_keeps_original_agreement_and_adds_adjudication():
    review = human_review()

    assert review["status"] == "rated_and_adjudicated"
    assert [sheet["labeled"] for sheet in review["sheets"].values()] == [40, 40]
    assert review["results"]["agreed"] == 32
    assert review["results"]["kappa"]["kappa"] == pytest.approx(0.520958)
    adjudication = review["adjudication"]
    assert adjudication["unresolved"] == 0 and len(adjudication["decisions"]) == 8
    final = adjudication["adjudicated_support_rates"]
    assert {k: v["k"] for k, v in final["all"].items()} == {"supported": 31, "unsupported": 6,
                                                            "contradicted": 3}
    assert all(final[run]["supported"]["n"] == 10 for run in final if run != "all")


def test_incomplete_adjudication_stays_pending(tmp_path, monkeypatch):
    from scripts import summarize_final_models as sfm
    from scripts.summarize_final_models import read_adjudication
    monkeypatch.setattr(sfm, "BACKEND", tmp_path)
    a = {"C001": {"label": "S"}}
    b = {"C001": {"label": "C"}}
    path = tmp_path / "adjudication.csv"
    path.write_text("claim_id,rater_A,rater_B,final_label,adjudicator,date,reason\nC001,S,C,,,,\n")
    result = read_adjudication(path, [{"claim_id": "C001"}], {"runs": [], "claims": {}}, a, b)
    assert result["unresolved"] == 1 and result["adjudicated_support_rates"] is None


def test_adjudication_requires_a_reason(tmp_path):
    from scripts.summarize_final_models import read_adjudication
    a = {"C001": {"label": "S"}}
    b = {"C001": {"label": "C"}}
    path = tmp_path / "adjudication.csv"
    path.write_text("claim_id,rater_A,rater_B,final_label,adjudicator,date,reason\nC001,S,C,C,Alex,2026-11-30,\n")
    with pytest.raises(ValueError, match="reason"):
        read_adjudication(path, [{"claim_id": "C001"}], {"runs": [], "claims": {}}, a, b)


def test_review_validation_rejects_duplicate_claim_ids(tmp_path):
    rater_file = tmp_path / "rater.csv"
    rater_file.write_text("claim_id,label\nC001,S\nC001,U\n")

    with pytest.raises(ValueError, match="duplicate"):
        read_review_rows(rater_file, {"C001"})
