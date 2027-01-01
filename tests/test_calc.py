"""Tests for the bill-splitting rule. No database needed."""
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.calc import BillInput, calculate

OCT_2026 = {
    "bill_month": "2026-10",
    "total_amount": 5223,
    "main_units": 860,
    "water_amount": 183,
    "water_split": 5,
    "users": [
        {"name": "Sandeep", "prev_reading": 43224, "curr_reading": 43724},
        {"name": "Sourav", "prev_reading": 17922, "curr_reading": 18060},
        {"name": "Somun", "prev_reading": 12636, "curr_reading": 12771},
    ],
}


def test_october_sheet_matches_hand_calculation():
    r = calculate(BillInput(**OCT_2026))
    assert r.rate == Decimal("6.1")
    assert [u.units for u in r.users] == [500, 138, 135]
    assert [u.energy_amount for u in r.users] == [3050, 842, 824]
    assert r.sum_energy == 4716
    assert r.leftover == 507
    assert r.shared_each == 169
    assert r.water_each == 37
    assert [u.total_amount for u in r.users] == [3256, 1048, 1030]


def test_without_water_bill():
    data = {**OCT_2026, "water_amount": 0}
    r = calculate(BillInput(**data))
    assert r.water_each == 0
    assert [u.total_amount for u in r.users] == [3219, 1011, 993]


def test_water_split_defaults_to_number_of_users():
    data = {**OCT_2026, "water_amount": 90, "water_split": 0}
    r = calculate(BillInput(**data))
    assert r.water_split == 3
    assert r.water_each == 30


def test_rate_with_two_decimals():
    data = {**OCT_2026, "rate_decimals": 2}
    r = calculate(BillInput(**data))
    assert r.rate == Decimal("6.07")
    assert r.sum_energy == 3035 + 838 + 819  # 500, 138, 135 x 6.07 rounded
    assert r.leftover == 5223 - r.sum_energy


def test_leftover_always_adds_back_to_bill_when_it_divides_evenly():
    r = calculate(BillInput(**{**OCT_2026, "water_amount": 0}))
    assert r.grand_total == r.total_amount


def test_single_user_pays_whole_bill():
    data = {**OCT_2026, "water_amount": 0,
            "users": [{"name": "Only", "prev_reading": 0, "curr_reading": 100}]}
    r = calculate(BillInput(**data))
    assert r.users[0].total_amount == 5223


def test_warning_when_user_units_exceed_main_meter():
    data = {**OCT_2026, "main_units": 500}
    r = calculate(BillInput(**data))
    assert any("more than the main meter" in w for w in r.warnings)


def test_negative_leftover_is_warned():
    data = {**OCT_2026, "main_units": 773, "total_amount": 4700}  # rate rounds up to 6.1
    r = calculate(BillInput(**data))
    assert r.leftover < 0
    assert any("negative" in w for w in r.warnings)


def test_names_are_trimmed():
    data = {**OCT_2026, "users": [{"name": "  Sandeep ", "prev_reading": 1, "curr_reading": 2}]}
    assert calculate(BillInput(**data)).users[0].name == "Sandeep"


@pytest.mark.parametrize("bad", [
    {"total_amount": 0},
    {"main_units": 0},
    {"bill_month": "10-2026"},
    {"users": []},
    {"users": [{"name": "", "prev_reading": 1, "curr_reading": 2}]},
    {"users": [{"name": "X", "prev_reading": 10, "curr_reading": 5}]},
    {"water_amount": -1},
])
def test_invalid_input_is_rejected(bad):
    with pytest.raises(ValidationError):
        BillInput(**{**OCT_2026, **bad})
