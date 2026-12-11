"""What gets read from a document.

Amounts are kept as text and turned into Decimal for math, so no cents are
lost to rounding. Anything that isn't a plain number is rejected, not guessed.
"""

from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Annotated, Optional

from pydantic import AfterValidator, BaseModel, Field


def plain_number(text):
    try:
        number = Decimal(text.strip())
    except InvalidOperation:
        raise ValueError(f"not a plain number: {text!r}") from None
    if not number.is_finite():
        raise ValueError(f"not a plain number: {text!r}")
    return format(number, "f")


def iso_date(text):
    return date.fromisoformat(text.strip()).isoformat()


Number = Annotated[str, AfterValidator(plain_number)]
Day = Annotated[str, AfterValidator(iso_date)]


class Line(BaseModel):
    description: str
    quantity: Number = Field(description="Digits and a dot only. 1 if no quantity is printed.")
    unit_price: Optional[Number] = Field(description="Price for one, if printed. Digits and a dot only.")
    amount: Optional[Number] = Field(description="Amount for the whole line, if printed. Digits and a dot only.")
    alcohol: bool = Field(description="True if this is an alcoholic drink. Alcohol-free drinks are false.")


class Document(BaseModel):
    vendor: Optional[str] = Field(description="Company that issued it, exactly as printed")
    number: Optional[str] = Field(description="Invoice number, exactly as printed")
    date: Optional[Day] = Field(description="Issue date as YYYY-MM-DD")
    time: Optional[str] = Field(description="Time on a receipt as HH:MM, 24 hour")
    order_number: Optional[str] = Field(description="Purchase order number, exactly as printed")
    bank_account: Optional[str] = Field(description="Account to pay into, exactly as printed")
    items: list[Line]
    subtotal: Optional[Number] = Field(description="Digits and a dot only, such as 1234.50")
    tax: Optional[Number] = Field(description="Tax amount, not the rate. Digits and a dot only.")
    total: Optional[Number] = Field(description="Final total as printed. Digits and a dot only.")
