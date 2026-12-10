"""Wiring: concrete implementations behind the accounts interfaces."""

import uuid

from sqlalchemy.orm import Session

from bemfarma.modules.accounts import commands, queries
from bemfarma.modules.accounts.dtos import AddressDTO, AddressInput, CustomerDTO, TokenPairDTO
from bemfarma.modules.accounts.interfaces import AccountsService
from bemfarma.platform.auth.tokens import TokenSettings


class OrmAccountsService:
    """Accounts commands and queries backed by the context's own PostgreSQL schema."""

    def __init__(self, session: Session, tokens: TokenSettings) -> None:
        self.session = session
        self.tokens = tokens

    def register_customer(self, *, email: str, password: str, full_name: str, cpf: str) -> CustomerDTO:
        return commands.register_customer(
            self.session, email=email, password=password, full_name=full_name, cpf=cpf
        )

    def login(self, *, email: str, password: str) -> TokenPairDTO:
        return commands.login(self.session, email=email, password=password, tokens=self.tokens)

    def refresh_session(self, *, refresh_token: str) -> TokenPairDTO:
        return commands.refresh_session(self.session, refresh_token=refresh_token, tokens=self.tokens)

    def logout(self, *, refresh_token: str) -> None:
        commands.logout(self.session, refresh_token=refresh_token, tokens=self.tokens)

    def is_active_user(self, *, user_id: uuid.UUID) -> bool:
        return queries.is_active_user(self.session, user_id=user_id)

    def get_customer(self, *, customer_id: uuid.UUID) -> CustomerDTO:
        return queries.get_customer(self.session, customer_id=customer_id)

    def list_addresses(self, *, customer_id: uuid.UUID) -> list[AddressDTO]:
        return queries.list_addresses(self.session, customer_id=customer_id)

    def add_address(
        self, *, customer_id: uuid.UUID, address: AddressInput, make_default: bool = False
    ) -> AddressDTO:
        return commands.add_address(
            self.session, customer_id=customer_id, address=address, make_default=make_default
        )


def get_accounts_service(session: Session, tokens: TokenSettings) -> AccountsService:
    return OrmAccountsService(session, tokens)
