"""Request and response shapes. Validation happens here, before any business logic."""
import uuid
from datetime import datetime
from typing import Annotated
from zoneinfo import available_timezones

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, StringConstraints

CURRENCIES = ("AED", "AUD", "BDT", "BRL", "CAD", "CHF", "CNY", "EUR", "GBP", "HKD", "IDR", "INR",
              "JPY", "KRW", "LKR", "MYR", "NPR", "NZD", "PKR", "SAR", "SGD", "THB", "USD", "ZAR")


def known_timezone(value: str) -> str:
    if value not in available_timezones():
        raise ValueError("Choose a valid time zone.")
    return value


def known_currency(value: str) -> str:
    if value not in CURRENCIES:
        raise ValueError("Choose a currency from the list.")
    return value


Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
NewPassword = Annotated[str, StringConstraints(min_length=8, max_length=128)]
Timezone = Annotated[str, AfterValidator(known_timezone)]
Currency = Annotated[str, AfterValidator(known_currency)]


class RegisterIn(BaseModel):
    name: Name
    email: EmailStr
    password: NewPassword
    timezone: Timezone = "UTC"
    currency: Currency = "USD"


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    email: str
    timezone: str
    currency: str
    created_at: datetime


class SessionOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ProfileIn(BaseModel):
    name: Name
    timezone: Timezone
    currency: Currency


class PasswordIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: NewPassword
