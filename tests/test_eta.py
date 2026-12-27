
"""Tests for estimated delivery time calculations."""

from app.services.eta import estimate_eta_minutes


def test_eta_is_zero_at_delivery_location():
    eta = estimate_eta_minutes(
        12.975, 77.605,
        12.975, 77.605,
    )
    assert eta == 0


def test_eta_is_positive_for_different_locations():
    eta = estimate_eta_minutes(
        12.975, 77.605,
        12.985, 77.615,
    )
    assert isinstance(eta, int)
    assert eta > 0


def test_eta_is_none_without_rider_location():
    eta = estimate_eta_minutes(
        None, None,
        12.975, 77.605,
    )
    assert eta is None


def test_eta_includes_restaurant_preparation_time():
    eta_without_prep = estimate_eta_minutes(
        12.975, 77.605,
        12.985, 77.615,
    )

    eta_with_prep = estimate_eta_minutes(
        12.975, 77.605,
        12.985, 77.615,
        prep_minutes=15,
    )

    assert eta_with_prep == eta_without_prep + 15
