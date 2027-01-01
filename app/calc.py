"""The bill-splitting rule. This is the only place the maths lives.

Steps (same as the hand-written sheet):
1. rate      = total bill amount / units advanced on the main meter
               (rounded to `rate_decimals` places, default 1 -> 6.1)
2. energy    = each user's units x rate, rounded to whole rupees
3. leftover  = total bill amount - sum of all energy amounts
4. shared    = leftover / number of users, rounded to whole rupees
5. water     = water bill / water_split, rounded to whole rupees (optional)
6. total     = energy + shared + water
"""
from decimal import Decimal, ROUND_HALF_UP

from pydantic import BaseModel, Field, model_validator

RUPEE = Decimal("1")


def _round(value: Decimal, places: int) -> Decimal:
    return value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


class UserReading(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    prev_reading: Decimal = Field(ge=0)
    curr_reading: Decimal = Field(ge=0)

    @model_validator(mode="after")
    def _check_order(self):
        if self.curr_reading < self.prev_reading:
            raise ValueError(f"{self.name}: current reading is lower than previous reading")
        return self


class BillInput(BaseModel):
    bill_month: str = Field(pattern=r"^\d{4}-\d{2}$")  # e.g. 2026-10
    total_amount: Decimal = Field(gt=0)
    main_units: Decimal = Field(gt=0)
    rate_decimals: int = Field(default=1, ge=0, le=4)
    water_amount: Decimal = Field(default=Decimal(0), ge=0)
    water_split: int = Field(default=0, ge=0)  # 0 means "same as number of users"
    users: list[UserReading] = Field(min_length=1, max_length=50)


class UserResult(BaseModel):
    name: str
    prev_reading: Decimal
    curr_reading: Decimal
    units: Decimal
    energy_amount: Decimal
    shared_amount: Decimal
    water_amount: Decimal
    total_amount: Decimal


class BillResult(BaseModel):
    bill_month: str
    total_amount: Decimal
    main_units: Decimal
    rate: Decimal
    sum_user_units: Decimal
    sum_energy: Decimal
    leftover: Decimal
    shared_each: Decimal
    water_amount: Decimal
    water_split: int
    water_each: Decimal
    grand_total: Decimal
    warnings: list[str]
    users: list[UserResult]


def calculate(bill: BillInput) -> BillResult:
    rate = _round(bill.total_amount / bill.main_units, bill.rate_decimals)
    count = len(bill.users)

    rows = []
    for u in bill.users:
        units = u.curr_reading - u.prev_reading
        rows.append((u, units, _round(units * rate, 0)))

    sum_units = sum((r[1] for r in rows), Decimal(0))
    sum_energy = sum((r[2] for r in rows), Decimal(0))
    leftover = bill.total_amount - sum_energy
    shared_each = _round(leftover / count, 0)

    water_split = bill.water_split or count
    water_each = _round(bill.water_amount / water_split, 0) if bill.water_amount else Decimal(0)

    users = [
        UserResult(
            name=u.name.strip(),
            prev_reading=u.prev_reading,
            curr_reading=u.curr_reading,
            units=units,
            energy_amount=energy,
            shared_amount=shared_each,
            water_amount=water_each,
            total_amount=energy + shared_each + water_each,
        )
        for u, units, energy in rows
    ]

    warnings = []
    if sum_units > bill.main_units:
        warnings.append("Users' units add up to more than the main meter units. Please re-check readings.")
    if leftover < 0:
        warnings.append("Leftover is negative, so each user's share reduces their amount.")

    return BillResult(
        bill_month=bill.bill_month,
        total_amount=bill.total_amount,
        main_units=bill.main_units,
        rate=rate,
        sum_user_units=sum_units,
        sum_energy=sum_energy,
        leftover=leftover,
        shared_each=shared_each,
        water_amount=bill.water_amount,
        water_split=water_split,
        water_each=water_each,
        grand_total=sum((x.total_amount for x in users), Decimal(0)),
        warnings=warnings,
        users=users,
    )
