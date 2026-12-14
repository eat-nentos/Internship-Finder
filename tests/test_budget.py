from internfinder.budget import CreditGuard


def test_max_steps():
    g = CreditGuard(max_usd=0.50, cost_per_step_usd=0.016)
    assert g.max_steps == 31


def test_three_runs_fit_then_refuse():
    g = CreditGuard(max_usd=0.50, cost_per_step_usd=0.016, steps_per_run=8, margin=2)
    assert g.reserve() and g.settle(8) is None
    assert g.reserve() and g.settle(8) is None
    assert g.reserve() and g.settle(8) is None
    assert not g.reserve()


def test_none_settlement_charges_full_reservation():
    g = CreditGuard(max_usd=0.50, cost_per_step_usd=0.016, steps_per_run=8, margin=2)
    g.reserve()
    g.settle(None)
    assert g.spent_steps == 10


def test_release_charges_nothing():
    g = CreditGuard(max_usd=0.50, cost_per_step_usd=0.016)
    g.reserve()
    g.release()
    assert g.spent_steps == 0 and g.reserved_steps == 0