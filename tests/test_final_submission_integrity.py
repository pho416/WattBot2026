from tools.verify_final_submission import verify


def test_final_submission_intact():
    assert verify() == []
