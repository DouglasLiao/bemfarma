"""Wiring: concrete implementations behind the accounts interfaces."""

import uuid

from bemfarma.modules.accounts import commands, queries
from bemfarma.modules.accounts.dtos import AddressDTO, AddressInput, CustomerDTO, TokenPairDTO
from bemfarma.modules.accounts.interfaces import AccountsService


class OrmAccountsService:
    """Accounts commands and queries backed by the context's own PostgreSQL schema."""

    def register_customer(self, *, email: str, password: str, full_name: str, cpf: str) -> CustomerDTO:
        return commands.register_customer(email=email, password=password, full_name=full_name, cpf=cpf)

    def login(self, *, email: str, password: str) -> TokenPairDTO:
        return commands.login(email=email, password=password)

    def refresh_session(self, *, refresh_token: str) -> TokenPairDTO:
        return commands.refresh_session(refresh_token=refresh_token)

    def logout(self, *, refresh_token: str) -> None:
        commands.logout(refresh_token=refresh_token)

    def get_customer(self, *, customer_id: uuid.UUID) -> CustomerDTO:
        return queries.get_customer(customer_id=customer_id)

    def list_addresses(self, *, customer_id: uuid.UUID) -> list[AddressDTO]:
        return queries.list_addresses(customer_id=customer_id)

    def add_address(
        self, *, customer_id: uuid.UUID, address: AddressInput, make_default: bool = False
    ) -> AddressDTO:
        return commands.add_address(customer_id=customer_id, address=address, make_default=make_default)


def get_accounts_service() -> AccountsService:
    return OrmAccountsService()
