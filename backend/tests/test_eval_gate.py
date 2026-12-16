import run_eval


def test_eval_gates_pass():
    metrics = run_eval.evaluate()
    assert run_eval.check_gates(metrics) == []
    assert metrics["silent_errors"] == 0
    assert metrics["injected_caught"] == 1.0
