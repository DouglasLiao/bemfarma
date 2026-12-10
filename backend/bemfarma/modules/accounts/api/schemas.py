"""Request validation and response serialization of the accounts HTTP adapter."""

import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints

from bemfarma.shared.brazil import BrazilianState

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Password = Annotated[str, Field(min_length=1, max_length=128)]


class RegisterSchema(BaseModel):
    email: Annotated[EmailStr, Field(max_length=254)]
    password: Password
    full_name: Annotated[Text, Field(max_length=150)]
    cpf: Annotated[Text, Field(max_length=14)]


class LoginSchema(BaseModel):
    email: Annotated[EmailStr, Field(max_length=254)]
    password: Password


class RefreshTokenSchema(BaseModel):
    refresh_token: Annotated[Text, Field(max_length=2048)]


class AddressInputSchema(BaseModel):
    recipient_name: Annotated[Text, Field(max_length=150)]
    postal_code: Annotated[Text, Field(max_length=9)]
    street: Annotated[Text, Field(max_length=200)]
    number: Annotated[Text, Field(max_length=20)]
    complement: Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)] = ''
    district: Annotated[Text, Field(max_length=100)]
    city: Annotated[Text, Field(max_length=100)]
    state: BrazilianState
    make_default: bool = False


class CustomerSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str
    masked_cpf: str | None


class TokenPairSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    access_token: str
    refresh_token: str
    access_expires_at: datetime
    refresh_expires_at: datetime


class AddressSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    recipient_name: str
    postal_code: str
    street: str
    number: str
    complement: str
    district: str
    city: str
    state: str
    is_default: bool


class AddressListSchema(BaseModel):
    results: list[AddressSchema]
