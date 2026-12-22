"""Contracts that the accounts HTTP adapter depends on (dependency inversion)."""

import uuid
from typing import Protocol

from bemfarma.modules.accounts.dtos import AddressDTO, AddressInput, CustomerDTO, TokenPairDTO


class AccountsService(Protocol):
    def register_customer(self, *, email: str, password: str, full_name: str, cpf: str) -> CustomerDTO: ...

    def login(self, *, email: str, password: str) -> TokenPairDTO: ...

    def refresh_session(self, *, refresh_token: str) -> TokenPairDTO: ...

    def logout(self, *, refresh_token: str) -> None: ...

    def get_customer(self, *, customer_id: uuid.UUID) -> CustomerDTO: ...

    def list_addresses(self, *, customer_id: uuid.UUID) -> list[AddressDTO]: ...

    def add_address(
        self, *, customer_id: uuid.UUID, address: AddressInput, make_default: bool = False
    ) -> AddressDTO: ...
