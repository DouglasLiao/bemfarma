# Template de Arquitetura — Monolito Modular + Feature-Based

> **BemFarma note:** this is a generic reference, not a description of this repository. Paths and layers
> such as `app/modules/`, `facade.py`, `repositories.py`, and `src/pages/` do not exist here. For the real
> layout, see [backend/README.md](backend/README.md), [frontend/README.md](frontend/README.md), and the
> [ADRs](docs/adr/README.md).

> **Origem**: padrão extraído do monorepo BaseTCG (`tcg-backend` FastAPI + `tcg-frontend` React 19).
> **Objetivo**: servir de molde reutilizável para projetos novos. Este documento descreve o *padrão*,
> não o projeto — nomes de domínio aparecem como placeholders (`<module>`, `<Module>`, `<Entity>`, `<feature>`).
>
> Regras vivas e específicas do BaseTCG continuam em `.agents/rules/` e nos `AGENTS.md` de cada repo.
> Este arquivo é o ponto de partida quando se abre um repositório novo.

---

## 1. A ideia central: um slice vertical, duas metades

A arquitetura é **uma só**, aplicada em dois lados. Cada domínio de negócio existe como uma fatia
vertical que atravessa o stack inteiro, e as fatias dos dois lados têm o **mesmo nome**.

| Domínio | Backend (monolito modular) | Banco (schema lógico) | Frontend (feature slice) | Páginas |
|---|---|---|---|---|
| Contas | `app/modules/accounts/` | `accounts.*` | `src/features/auth/` | `src/pages/customer/profile/` |
| Catálogo | `app/modules/catalog/` | `catalog.*` | `src/features/catalog/` | `src/pages/customer/catalog/` |
| `<domínio>` | `app/modules/<module>/` | `<module>.*` | `src/features/<feature>/` | `src/pages/<area>/<name>/` |

**Regra de ouro dos dois lados**: um slice é dono do seu estado, da sua lógica e do seu contrato.
Ninguém atravessa a fronteira de outro slice por dentro — só pela porta da frente (Facade no backend,
barrel `index.ts` no frontend).

### 1.1. As quatro invariantes que sustentam tudo

1. **Isolamento** — nenhum slice importa as entranhas de outro.
2. **Inversão de dependência** — a lógica de negócio depende de contratos abstratos, nunca de infraestrutura.
3. **Direção única do fluxo HTTP** — detalhes de HTTP vivem apenas na borda; nunca vazam para dentro.
4. **Contrato por código de string** — a comunicação de erro/sucesso entre as metades é um código
   estável (`error.<context>_<detail>`), nunca uma mensagem humana.

---

# PARTE I — Backend: Monolito Modular (Vertical Slicing)

## 2. Estrutura de diretórios

```
app/
├── main.py                     # Composition root: monta o app e registra os routers de cada módulo
├── core/                       # Infraestrutura compartilhada — PURA, sem HTTP, sem domínio
│   ├── config.py               # Settings tipadas (Pydantic BaseSettings), validadas no boot
│   ├── database.py             # Engine async e sessão por banco; sem modelos de domínio
│   ├── messaging/              # Outbox, Kafka producer/consumer, contratos de eventos
│   ├── repository.py           # BaseRepository[ModelT] genérico
│   ├── facade.py               # BaseFacade abstrato
│   ├── exceptions.py           # BaseDomainException + taxonomia raiz
│   ├── security.py             # Protocolo CurrentUser, JWT, hashing
│   ├── pagination.py           # Envelope de paginação padrão
│   └── <infra>.py              # redis, s3, celery, email, metrics, logging...
└── modules/
    ├── <module>/               # UM domínio de negócio = UM módulo
    │   ├── interfaces.py       # (1) Contratos abstratos
    │   ├── repositories.py     # (2) Persistência
    │   ├── services.py         # (3) Regra de negócio pura
    │   ├── api.py              # (4) Controllers HTTP
    │   ├── models.py           # (5) ORM
    │   ├── schemas.py          # (6) Validação/serialização
    │   ├── facade.py           #  +  Porta pública para outros módulos
    │   ├── dependencies.py     #  +  Injeção de dependência (a fiação)
    │   ├── exceptions.py       #  +  Exceções de domínio do módulo
    │   ├── tasks.py            #  +  Handlers de evento / jobs assíncronos
    │   ├── constants.py        #  +  Constantes e enums do domínio
    │   ├── ports/              #  +  Contratos de integrações externas (hexagonal)
    │   └── adapters/           #  +  Implementações concretas dos ports
    └── <outro_module>/
```

## 3. Anatomia de um módulo: as 6 camadas obrigatórias

A ordem abaixo é a ordem de dependência. Cada camada só conhece as de cima dela na tabela.

| # | Arquivo | Responsabilidade | PODE importar | É PROIBIDO |
|---|---|---|---|---|
| 1 | `interfaces.py` | Contratos abstratos (`abc.ABC`, `@abc.abstractmethod`) de repositório, service e facade | `models`, `schemas`, stdlib | implementação de qualquer tipo |
| 2 | `repositories.py` | Única porta de saída para o banco. Implementa `interfaces` + herda `BaseRepository` | SQLAlchemy, `models`, `interfaces` | FastAPI, regra de negócio |
| 3 | `services.py` | Regra de negócio pura. Recebe interfaces no `__init__` | `interfaces`, `models`, `schemas`, `exceptions` | **SQLAlchemy, `AsyncSession`, FastAPI, `HTTPException`, `status`** |
| 4 | `api.py` | Controllers `async def`. Valida payload, traduz exceções, mexe em cookies | FastAPI, `schemas`, `dependencies`, `exceptions` | SQL direto, regra de negócio |
| 5 | `models.py` | Tabelas SQLAlchemy mapeadas no schema lógico do módulo | `core.database` | models de outro módulo |
| 6 | `schemas.py` | Pydantic V2 (`model_config = ConfigDict(...)`) | Pydantic, enums do módulo | ORM, SQLAlchemy |

### 3.1. O fluxo de uma requisição

```
HTTP request
    │
    ▼
api.py ───── valida com schemas.py, resolve deps via dependencies.py
    │        traduz DomainException → HTTPException(status.HTTP_4XX, "error.<code>")
    ▼
services.py ─ regra de negócio pura; levanta exceções de domínio tipadas
    │        (não sabe que existe HTTP, não sabe que existe SQL)
    ▼
IRepository ─ contrato abstrato de interfaces.py
    │
    ▼
repositories.py ─ SQLAlchemy async sobre models.py
    │
    ▼
PostgreSQL (schema lógico <module>.*)
```

Cruzando a fronteira:

```
outro módulo ──► <Module>Facade ──► IService ──► IRepository      (leitura síncrona)
command ──► outbox na mesma transação ──► relay Kafka ──► consumer/inbox de outro módulo
```

## 4. Esqueletos de código

Troque `<module>` / `<Module>` / `<Entity>` pelo domínio. Todo código em inglês.

### 4.1. `interfaces.py` — os contratos vêm primeiro

```python
import abc
from uuid import UUID

from app.modules.<module>.models import <Entity>
from app.modules.<module>.schemas import <Entity>Create


class I<Module>Repository(abc.ABC):
    """Abstract contract for <Module> database operations."""

    @abc.abstractmethod
    async def get_by_id(self, entity_id: UUID) -> <Entity> | None:
        pass

    @abc.abstractmethod
    async def list_for_owner(self, owner_id: UUID) -> list[<Entity>]:
        pass

    @abc.abstractmethod
    async def save(self, entity: <Entity>) -> <Entity>:
        pass


class I<Module>Service(abc.ABC):
    """Abstract contract for <Module> business operations."""

    @abc.abstractmethod
    async def create_<entity>(self, owner_id: UUID, data: <Entity>Create) -> <Entity>:
        pass


class I<Module>Facade(abc.ABC):
    """Public cross-module read contract. Returns primitives/dicts, never ORM models."""

    @abc.abstractmethod
    async def get_<entity>_summary(self, entity_id: UUID) -> dict[str, str] | None:
        pass


class IEventOutbox(abc.ABC):
    """Persistence contract sharing the domain write transaction."""

    @abc.abstractmethod
    async def append(self, event_type: str, payload: dict[str, str]) -> None:
        pass
```

### 4.2. `models.py` — schema lógico e soft links

```python
import uuid
from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Index, String
from sqlalchemy.dialects.postgresql import JSONB, UUID

from app.core.database import Base


class <Entity>(Base):
    """One row of the <module> domain."""

    __tablename__ = "<entities>"
    __table_args__ = (
        Index("ix_<module>_<entities>_owner", "owner_id"),
        {"schema": "<module>"},          # <<< isolamento lógico no Postgres
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # Soft link: aponta para accounts.users SEM Foreign Key física (schema diferente).
    # A validação de existência é responsabilidade do service, via Facade do módulo dono.
    owner_id = Column(UUID(as_uuid=True), nullable=False, index=True)

    name = Column(String(120), nullable=False)
    attributes = Column(JSONB, nullable=True)   # metadados dinâmicos, sem migration por campo
    created_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc).replace(tzinfo=None),
        nullable=False,
    )
```

### 4.3. `repositories.py` — o único lugar com SQL

```python
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.repository import BaseRepository
from app.modules.<module>.interfaces import I<Module>Repository
from app.modules.<module>.models import <Entity>


class Postgres<Module>Repository(BaseRepository[<Entity>], I<Module>Repository):
    """Concrete async SQLAlchemy implementation of the <Module> repository contract."""

    def __init__(self, db: AsyncSession) -> None:
        super().__init__(db, <Entity>)

    async def list_for_owner(self, owner_id: UUID) -> list[<Entity>]:
        stmt = (
            select(<Entity>)
            .where(<Entity>.owner_id == owner_id)
            .options(selectinload(<Entity>.children))   # nunca lazy-load em loop (N+1)
        )
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def save(self, entity: <Entity>) -> <Entity>:
        return await self.add(entity)
```

### 4.4. `services.py` — regra pura, zero infraestrutura

```python
from uuid import UUID

# Exemplo simplificado: outbox é um port ligado à mesma unidade de trabalho do repositório.
from app.modules.<module>.exceptions import <Entity>NotFoundError, <Entity>QuotaExceededError
from app.modules.<module>.interfaces import I<Module>Repository, I<Module>Service, IEventOutbox
from app.modules.<module>.models import <Entity>
from app.modules.<module>.schemas import <Entity>Create

MAX_<ENTITIES>_PER_OWNER = 50


class <Module>Service(I<Module>Service):
    """Pure domain service. Knows nothing about HTTP, SQL or transports."""

    def __init__(self, repo: I<Module>Repository, outbox: IEventOutbox) -> None:
        self.repo = repo                      # <<< contratos abstratos, injetados
        self.outbox = outbox

    async def create_<entity>(self, owner_id: UUID, data: <Entity>Create) -> <Entity>:
        existing = await self.repo.list_for_owner(owner_id)
        if len(existing) >= MAX_<ENTITIES>_PER_OWNER:
            raise <Entity>QuotaExceededError(owner_id)      # exceção de DOMÍNIO

        entity = await self.repo.save(
            <Entity>(owner_id=owner_id, name=data.name.strip())
        )

        # Evento é persistido na mesma transação da mutação; relay publica após o commit.
        await self.outbox.append(
            "<module>.<entity>.created",
            {"entity_id": str(entity.id), "owner_id": str(owner_id)},
        )
        return entity

    async def get_<entity>(self, entity_id: UUID) -> <Entity>:
        entity = await self.repo.get_by_id(entity_id)
        if not entity:
            raise <Entity>NotFoundError(str(entity_id))
        return entity
```

### 4.5. `exceptions.py` — códigos estáveis para o frontend

```python
class <Module>DomainException(Exception):
    """Base exception for the <Module> domain."""

    def __init__(self, message: str, code: str) -> None:
        super().__init__(message)
        self.message = message
        self.code = code


class <Entity>NotFoundError(<Module>DomainException):
    def __init__(self, entity_id: str) -> None:
        super().__init__(
            f"<Entity> '{entity_id}' not found.",
            "error.<entity>_not_found",        # <<< chave que o frontend traduz
        )


class <Entity>QuotaExceededError(<Module>DomainException):
    def __init__(self, owner_id: object) -> None:
        super().__init__(
            f"Owner '{owner_id}' exceeded the <entity> quota.",
            "error.<entity>_quota_exceeded",
        )
```

### 4.6. `dependencies.py` — a fiação (tipos abstratos como retorno)

```python
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.modules.<module>.facade import <Module>Facade
from app.modules.<module>.interfaces import I<Module>Facade, I<Module>Repository, I<Module>Service
from app.modules.<module>.repositories import Postgres<Module>Repository
from app.modules.<module>.services import <Module>Service


def get_<module>_repository(db: AsyncSession = Depends(get_db)) -> I<Module>Repository:
    return Postgres<Module>Repository(db)


def get_<module>_service(
    repo: I<Module>Repository = Depends(get_<module>_repository),
) -> I<Module>Service:
    return <Module>Service(repo)


def get_<module>_facade(
    service: I<Module>Service = Depends(get_<module>_service),
) -> I<Module>Facade:
    return <Module>Facade(service)
```

> A cadeia é sempre `repository → service → facade`, e **a anotação de retorno é a interface**,
> não a classe concreta. É isso que torna o service testável com um repositório falso.

### 4.7. `api.py` — a borda HTTP e a tradução de exceções

```python
import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.security import CurrentUser, get_current_user
from app.modules.<module>.dependencies import get_<module>_service
from app.modules.<module>.exceptions import <Entity>NotFoundError, <Entity>QuotaExceededError
from app.modules.<module>.interfaces import I<Module>Service
from app.modules.<module>.schemas import <Entity>Create, <Entity>Response

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/<module>", tags=["<Module>"])


@router.post(
    "/<entities>",
    response_model=<Entity>Response,
    status_code=status.HTTP_201_CREATED,
)
async def create_<entity>(
    body: <Entity>Create,
    current_user: CurrentUser = Depends(get_current_user),
    service: I<Module>Service = Depends(get_<module>_service),
) -> <Entity>Response:
    """Create a new <entity> owned by the authenticated user."""
    try:
        entity = await service.create_<entity>(current_user.id, body)
    except <Entity>QuotaExceededError:
        logger.warning("<Entity> quota exceeded for user_id=%s", current_user.id)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="error.<entity>_quota_exceeded",
        )
    return <Entity>Response.model_validate(entity)


@router.get("/<entities>/{entity_id}", response_model=<Entity>Response)
async def get_<entity>(
    entity_id: UUID,
    current_user: CurrentUser = Depends(get_current_user),
    service: I<Module>Service = Depends(get_<module>_service),
) -> <Entity>Response:
    """Get one <entity>, enforcing resource ownership."""
    try:
        entity = await service.get_<entity>(entity_id)
    except <Entity>NotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="error.<entity>_not_found",
        )

    if entity.owner_id != current_user.id:          # ownership SEMPRE verificada
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="error.forbidden",
        )
    return <Entity>Response.model_validate(entity)
```

Padrões não negociáveis do `api.py`:

- `async def` em todo controller.
- `status.HTTP_XXX_*` — nunca número cru (`201`, `404`).
- `detail` é sempre um código `error.<context>_<detail>`, nunca texto humano nem exceção crua.
- Ownership de recurso verificada antes de ler ou mutar (`entity.owner_id == current_user.id`).
- `CurrentUser` é um **protocolo** de `app.core.security` — assim módulos autenticam sem importar
  o model `User` do módulo de contas.

### 4.8. `facade.py` — a porta pública do módulo

```python
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.facade import BaseFacade
from app.modules.<module>.interfaces import I<Module>Facade, I<Module>Service
from app.modules.<module>.repositories import Postgres<Module>Repository
from app.modules.<module>.services import <Module>Service


class <Module>Facade(BaseFacade, I<Module>Facade):
    """Public Facade for synchronous cross-module reads."""

    def __init__(self, service: I<Module>Service) -> None:
        self.service = service

    @classmethod
    def from_db(cls, db: AsyncSession) -> "<Module>Facade":
        """Factory for contexts without FastAPI DI (tasks, workers, scripts)."""
        return cls(<Module>Service(Postgres<Module>Repository(db)))

    async def get_<entity>_summary(self, entity_id: UUID) -> dict[str, str] | None:
        entity = await self.service.get_<entity>(entity_id)
        # Devolve dados serializados — NUNCA um model ORM para fora do módulo
        return {"id": str(entity.id), "name": entity.name}
```

### 4.9. `tasks.py` — reagindo a eventos de outros módulos

```python
from app.core.database import AsyncSessionLocal
# O runtime Kafka entrega o envelope versionado ao handler depois de validar o contrato.
from app.modules.<module>.facade import <Module>Facade


async def handle_<other>_<fact>(payload: dict[str, str]) -> None:
    """React to a domain event published by another module."""
    async with AsyncSessionLocal() as db:
        facade = <Module>Facade.from_db(db)
        await facade.do_something(payload["entity_id"])
        await db.commit()


def register_<module>_event_handlers(consumer_registry: "ConsumerRegistry") -> None:
    """Register a Kafka handler; inbox and local effect commit atomically."""
    consumer_registry.subscribe("<other_module>.<entity>.<fact>", handle_<other>_<fact>)
```

## 5. Comunicação entre módulos — leitura síncrona e eventos Kafka

| Necessidade | Mecanismo | Como |
|---|---|---|
| **Ler** dado de outro domínio, agora | **Facade** | `facade = <Other>Facade.from_db(db)` → método público, retorno serializado |
| **Avisar** que algo mudou | **Outbox + Kafka** | Gravar evento na transação local; publicar depois do commit |

Proibido, sem exceção:

```python
# ❌ NUNCA — quebra o isolamento vertical
from app.modules.catalog.models import Card
from app.modules.catalog.repositories import PostgresCatalogRepository
from app.modules.accounts.services import AccountsService
```

```python
# ✅ SEMPRE — pela porta da frente
from app.modules.catalog.facade import CatalogFacade
```

Nomes de evento: `<module>.<entity>.<fato_no_passado>` — `accounts.kyc.status_changed`,
`<module>.<entity>.created`. O contrato versionado inclui `event_id`, `event_type`, `schema_version`,
`occurred_at`, `aggregate_id` e payload mínimo. O producer lê a outbox e publica em tópicos Kafka
(`<app>.<module>.<event>`). Kafka distribui fatos para consumidores independentes e projeções; não é
fonte de verdade nem substitui chamadas síncronas necessárias para validar invariantes.

Cada consumidor mantém inbox/idempotência e atualiza apenas seu próprio estado local. Assuma entrega
at-least-once, duplicatas e eventos fora de ordem: deduplique por `event_id`, use versão/sequence do
agregado quando a ordem importar, e torne handlers repetíveis. Configure retries limitados, fila de
dead letter, observabilidade e procedimento de replay. Nunca publique diretamente antes do commit:
grave outbox e mutação na mesma transação local.

## 6. Banco de dados: ownership modular e sincronização por Kafka

- Cada módulo é dono de seus modelos, migrations, tabelas e schema lógico (`<module>.*`).
- Para o monólito inicial, use um PostgreSQL físico com schema isolado por módulo. A separação lógica
  estabelece ownership; não implica um servidor/banco independente por domínio.
- Não permita leitura/escrita direta de tabelas de outro módulo. Use a Facade para leitura imediata
  que exige consistência transacional; publique eventos Kafka para replicar fatos em projeções ou
  estados derivados mantidos pelo módulo consumidor.
- Consumidores persistem inbox e atualização local atomicamente. Projeções são eventualmente
  consistentes e não podem autorizar checkout, cobrança, reserva ou outra invariável crítica; essas
  decisões consultam o contexto dono da verdade transacional.
- Toda alteração publicada grava a outbox na mesma transação da alteração do domínio. Um relay
  independente publica a outbox no Kafka e marca entrega após confirmação; retries podem duplicar.
- Planeje migrations e contratos de eventos compatíveis com versões em rollout. Mudanças incompatíveis
  exigem novo `event_type`/versão e migração coordenada dos consumidores.
- **Proibida** Foreign Key física entre schemas diferentes. Referência cruzada é **soft link**:
  coluna UUID sem constraint, validada no service via Facade do módulo dono.
  *Por quê*: é a FK física que, na prática, impede extrair um módulo depois. O soft link mantém a
  opção de virar serviço separado sem migração de dados.
- Tudo assíncrono: `sqlalchemy.ext.asyncio` + `asyncpg`, `await db.execute(...)`.
- `selectinload` (1→N) / `joinedload` (N→1) explícitos. Lazy-load dentro de loop é bug de performance.
- `JSONB` para metadados dinâmicos por tipo de entidade; FTS + índice GIN quando houver busca textual.

## 7. O núcleo compartilhado (`app/core/`)

Infraestrutura reutilizável e **pura**: `app/core/*` **não importa HTTP** (`fastapi.HTTPException`,
`fastapi.Request`, `fastapi.status`) e não conhece domínio nenhum.

| Arquivo | O que oferece |
|---|---|
| `config.py` | `Settings(BaseSettings)` — env vars tipadas, validadas no boot, flags por ambiente |
| `database.py` | engine async, `Base`, `UUIDMixin`, `SoftDeleteMixin`, `get_db()`; sem ownership de tabelas de domínio |
| `repository.py` | `BaseRepository[ModelT]`: `get_by_id`, `list_all`, `count`, `add`, `update`, `delete` (soft delete automático quando há o mixin) |
| `facade.py` | `BaseFacade` abstrato |
| `messaging/` | contratos versionados de eventos, outbox relay Kafka e consumidores com inbox/idempotência; transporte isolado do domínio |
| `exceptions.py` | `BaseDomainException` + `EntityNotFoundError`, `EntityConflictError`, `DomainValidationError`, `UnauthorizedDomainError`, `ForbiddenDomainError`, `BusinessRuleViolationError`, `IntegrationProviderError` |
| `security.py` | protocolo `CurrentUser`, emissão/validação de JWT, hashing |
| `pagination.py` | envelope de paginação padrão |

## 8. Integrações externas: Ports & Adapters

Quando o módulo fala com um provedor de fora (API de terceiro, storage, gateway):

```
app/modules/<module>/
├── ports/
│   └── <provider>_port.py      # Protocolo/ABC: o que o domínio PRECISA
└── adapters/
    └── <provider>/
        └── client.py           # Como esse provedor específico atende
```

O service depende do **port**. Trocar de provedor é escrever outro adapter. Múltiplos provedores
equivalentes pedem um `registry.py` + `strategy.py` (padrão Strategy) para seleção em runtime.

## 9. Checklist: criando um módulo novo no backend

1. `app/modules/<module>/__init__.py`.
2. `models.py` com `__table_args__ = {"schema": "<module>"}`; criar o schema lógico na migration.
3. `schemas.py` (Pydantic V2, `ConfigDict`).
4. `interfaces.py` — escrever os contratos **antes** da implementação.
5. `repositories.py` herdando `BaseRepository[<Entity>]` + a interface.
6. `exceptions.py` com os códigos `error.<context>_<detail>`.
7. `services.py` recebendo interfaces no `__init__`. Sem SQLAlchemy, sem FastAPI.
8. `dependencies.py` com a cadeia `repository → service → facade`.
9. `api.py` com o `router = APIRouter(prefix="/<module>", tags=["<Module>"])`.
10. `facade.py` se outro módulo precisar ler deste (com `from_db`).
11. `tasks.py` + consumidor Kafka e inbox se consumir eventos; producer publica apenas via outbox.
12. Registrar em `main.py`: `app.include_router(<module>_router, prefix=settings.API_V1_STR)`.
13. Migration (`make revision context=<context> m="..."` → `make migrate`).
14. Testes unitários do `services.py` com repositório mockado (a interface existe para isso).
15. Novas chaves `error.*`/`success.*` adicionadas ao dicionário i18n do frontend.

> No BaseTCG os passos 1–11 são gerados por `tcg_scaffold_module` (FastMCP). Num projeto novo,
> vale portar esse scaffold cedo — ele é o que mantém as 6 camadas honestas sob pressão de prazo.

---

# PARTE II — Frontend: Feature-Based Architecture

## 10. Estrutura de diretórios

```
src/
├── features/               # Domínios verticais — o coração da arquitetura
│   └── <feature>/
├── pages/                  # Camada de visão: containers declarativos por rota
│   ├── customer/<name>/
│   └── admin/<name>/
├── components/             # Primitivos agnósticos de domínio
│   ├── common/             # button/, modal/, error/, skeleton/, select/, checkbox/
│   ├── table/              # Table, TableHeader, TablePagination, cells/
│   ├── card-grid/
│   └── layout/             # Navbar, SubNav, BottomNavigation, Footer
├── core/                   # Fundação da aplicação
│   ├── query/              # queryClient.ts + queryKeys.ts
│   └── events/             # eventBus.ts tipado
├── store/                  # Stores globais Zustand (auth, cart, theme...)
├── api/                    # axios.ts — client HTTP + translateError()
├── routes/                 # AppRoutes.tsx
├── i18n/                   # ptbr.json — ÚNICA fonte de texto de UI
├── test/                   # test-utils.tsx — harness canônico de testes
└── config/                 # env.ts tipado
```

## 11. Anatomia de um feature slice

```
src/features/<feature>/
├── components/             # Subcomponentes apresentacionais + testes co-localizados
│   ├── <Feature>CardGrid.tsx
│   └── <Feature>CardGrid.test.tsx
├── hooks/                  # Lógica de negócio da feature
│   ├── use<Feature>.ts                 # hook orquestrador
│   ├── use<Feature>.test.ts
│   ├── use<Feature>Columns.ts          # definição de colunas de tabela
│   └── use<Feature>Queries.ts          # queries/mutations TanStack
├── services/               # Chamadas HTTP (ou client gerado por OpenAPI)
│   └── <feature>.ts
├── store/                  # Store Zustand local, se exclusiva da feature
├── types/                  # Contratos TypeScript do domínio
├── constants/              # Constantes e enums da feature
├── utils/                  # Funções puras da feature
└── index.ts                # Barrel export — a ÚNICA porta pública da feature
```

Em features grandes, `components/` se subdivide por área (`header/`, `table/`, `modals/`,
`metrics/`, `history/`), cada subpasta com seu próprio `index.ts`.

**Regra de fronteira**: outra feature ou página importa `@/features/<feature>` (o barrel).
Nunca `@/features/<feature>/hooks/useAlgoInterno`.

Nomenclatura dentro do slice: sem prefixo redundante de domínio. Em `features/admin/cards/`,
o arquivo é `CardsTable.tsx`, não `AdminCardsTable.tsx`.

## 12. O padrão Clean Delegating Container

> **Convenção dos exemplos**: nos blocos TS/TSX os placeholders aparecem *sem* os sinais `<>`
> (`Feature`, `Entity`, `FeatureCardGrid`) para não colidir com a sintaxe de generics e JSX.
> Nos caminhos e strings, o placeholder segue entre sinais (`@/features/<feature>`, `t('<feature>.key')`).

O padrão que evita *God Component*. Qualquer tela acima de ~250 linhas se decompõe em 3 camadas.

### Camada 1 — Hook de negócio (`use<Feature>.ts`)

Concentra estado, filtros, sincronização de URL, queries, mutations, modais e derivações.
Devolve um objeto plano de estado + handlers.

```ts
import { useState, useCallback } from 'react'
import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { useFeatureStore, type Entity } from '@/store/useFeatureStore'

export function useFeature() {
  const { t } = useTranslation()
  const { items, removeItem } = useFeatureStore()

  const [selectedIds, setSelectedIds] = useState<string[]>([])
  const [viewMode, setViewMode] = useState<'grid' | 'list'>('grid')

  const isAllSelected = items.length > 0 && selectedIds.length === items.length

  const handleToggleSelectAll = useCallback(() => {
    setSelectedIds(isAllSelected ? [] : items.map((i) => i.id))
  }, [isAllSelected, items])

  const handleRemove = useCallback(
    (item: Entity) => {
      removeItem(item.id)
      setSelectedIds((prev) => prev.filter((id) => id !== item.id))
      toast.info(t('<feature>.toast_item_removed', { name: item.name }))
    },
    [removeItem, t]
  )

  return { t, items, selectedIds, viewMode, setViewMode, isAllSelected, handleToggleSelectAll, handleRemove }
}
```

### Camada 2 — Hook de colunas (`use<Feature>Columns.ts`)

Define colunas de tabela **exclusivamente** com os geradores modulares de células.
Zero HTML/JSX inline na propriedade `cell:`.

```ts
import { useTranslation } from 'react-i18next'
import { renderCheckboxCell, renderCheckboxHeader, renderCurrency, renderSimpleText } from '@/components/table/cells'
import type { Column } from '@/components/table'
import type { Entity } from '@/features/<feature>/types'

export function useFeatureColumns(args: {
  selectedIds: string[]
  isAllSelected: boolean
  onToggleAll: () => void
  onToggleItem: (id: string) => void
}): Column<Entity>[] {
  const { t } = useTranslation()

  return [
    {
      key: 'select',
      header: renderCheckboxHeader({
        checked: args.isAllSelected,
        onChange: args.onToggleAll,
        ariaLabel: t('<feature>.select_all'),
        size: 'sm',
      }),
      className: 'w-10 text-center',
      cell: renderCheckboxCell({
        isChecked: (item) => args.selectedIds.includes(item.id),
        onChange: (item) => args.onToggleItem(item.id),
        ariaLabel: (item) => t('<feature>.select_item_aria', { name: item.name }),
        size: 'sm',
      }),
    },
    { key: 'name', header: t('<feature>.th_name'), cell: renderSimpleText((i) => i.name) },
    { key: 'price', header: t('<feature>.th_price'), cell: renderCurrency((i) => i.price) },
  ]
}
```

Precisa de uma célula que não existe? Crie o **gerador** em `src/components/table/cells/<modulo>.tsx`,
escreva o teste ao lado, reexporte no `index.ts` e use. Nunca improvise JSX na coluna.

### Camada 3 — Container delegador (`<Name>.tsx`)

Puramente declarativo: conecta o hook aos subcomponentes. Sem `useState`, sem `fetch`, sem lógica.

```tsx
import { useFeature, useFeatureColumns, FeatureCardGrid } from '@/features/<feature>'
import { Table } from '@/components/table'
import { BackButton } from '@/components/common/button'

export function <Name>() {
  const { items, viewMode, selectedIds, ...actions } = useFeature()
  const columns = useFeatureColumns({ selectedIds, ...actions })

  return (
    <div className="space-y-6 pb-16">
      <BackButton fallbackUrl="/<fallback>" />

      {viewMode === 'grid' ? (
        <FeatureCardGrid items={items} selectedIds={selectedIds} {...actions} />
      ) : (
        <Table data={items} columns={columns} keyExtractor={(item) => item.id} />
      )}
    </div>
  )
}
```

## 13. Camada de dados

### 13.1. Service HTTP da feature

```ts
import apiClient from '@/api/axios'
import type { Entity, EntityCreatePayload } from '@/features/<feature>/types'

export async function fetchEntities(): Promise<Entity[]> {
  const { data } = await apiClient.get<Entity[]>('/<module>/<entities>')
  return data
}

export async function createEntity(payload: EntityCreatePayload): Promise<Entity> {
  const { data } = await apiClient.post<Entity>('/<module>/<entities>', payload)
  return data
}
```

### 13.2. Query keys por fábrica (`src/core/query/queryKeys.ts`)

Nunca escreva array de key na mão — invalidação por prefixo depende da consistência.

```ts
const <feature>Keys = createQueryKeys<{ search?: string }>('<feature>')

<feature>Keys.all                      // ['<feature>']
<feature>Keys.list({ search: 'abc' })  // ['<feature>', 'list', { search: 'abc' }]
<feature>Keys.detail(id)               // ['<feature>', 'detail', id]
```

### 13.3. Client HTTP e tradução de erro (`src/api/axios.ts`)

- `withCredentials: true` — sessão por cookie HTTPOnly. **Nunca** JWT em `localStorage`.
- Interceptor que renova o token e enfileira as requisições em voo durante o refresh.
- `translateError(detailCode)` mapeia o código do backend (`error.<context>_<detail>`) para a string
  traduzida; código sem tradução cai num fallback e dispara evento de observabilidade.

### 13.4. Event bus do frontend (`src/core/events/eventBus.ts`)

Pub/sub tipado por um mapa de eventos (`FoundationEvents`) para features conversarem sem se importarem
mutuamente — o espelho, no cliente, do event bus do backend.

```ts
export interface FoundationEvents {
  'auth:unauthorized': { reason?: string }
  'auth:login': { userId: string; role?: string }
  '<feature>:<fato>': { id: string }
}
```

## 14. Páginas (`src/pages/`)

Cada página é uma pasta com exatamente três arquivos:

```
src/pages/<area>/<name>/
├── <Name>.tsx          # container delegador
├── <Name>.test.tsx     # teste co-localizado
└── index.ts            # export * from './<Name>'
```

Nomenclatura proibida:

| ❌ | ✅ | Motivo |
|---|---|---|
| `CatalogPage.tsx` | `Catalog.tsx` | sufixo `*Page` é redundante dentro de `pages/` |
| `AdminUsers.tsx` | `users/Users.tsx` | prefixo `Admin*` é redundante dentro de `pages/admin/` |

## 15. Limites rígidos e proibições do frontend

| Regra | Limite |
|---|---|
| Linhas por arquivo `.ts`/`.tsx` | **máx. 500** (exceção única: o dicionário i18n) |
| Container/página | **máx. 250–300**, ideal 100–200 |
| Componente ou hook | ideal 100–250 |

| ❌ Proibido | ✅ Correto |
|---|---|
| String literal no JSX | `t('context.key')` com a chave no dicionário i18n |
| `any` | tipo explícito; `z.infer<typeof schema>` em formulários |
| `../` / `../../` | alias absoluto `@/` |
| HTML/JSX inline em `cell:` | gerador de `@/components/table/cells` |
| Cor arbitrária (`bg-slate-800`, `#1a2b3c`) | token `var(--sys-*)` |
| `style={{ ... }}` inline | `className` com utilitários + tokens |
| Emoji / outra lib de ícones | `lucide-react` |
| `@keyframes` manual para entrada/saída | `framer-motion` |
| Banner de erro artesanal | `sonner` (`toast.success/error/info`) |
| `new QueryClient()` solto em teste | harness `@/test/test-utils` |
| Tipo manual paralelo ao do backend | tipo gerado do OpenAPI |

## 16. Testes do frontend

- **Unitário co-localizado**: todo `.ts`/`.tsx` tem seu `.test.ts(x)` ao lado. Sem exceção.
- **Harness único** `@/test/test-utils`: `renderWithProviders`, `renderHookWithProviders`,
  `createTestWrapper`, `createTestQueryClient`. Proibido recriar providers ad-hoc ou instanciar
  `new QueryClient()` solto — a divergência de config entre suítes é fonte de flake.
- **Mocks globais** no `jest.setup.ts` (i18n, toasts, Canvas 2D, `ResizeObserver`,
  `IntersectionObserver`). Não redeclarar localmente.
- **Seletores**: `getByRole` > `getByLabelText` > `getByPlaceholderText` > `getByText`.
  Proibido `container.querySelector('.classe')`.
- **E2E (Playwright) em `e2e/`**: 100% das páginas e features interativas, cobrindo happy path,
  estados vazios, validação de formulário, falha de rede/ErrorBoundary, RBAC e responsividade.

## 17. Checklist: criando uma feature nova no frontend

1. `src/features/<feature>/` com `types/`, `services/`, `hooks/`, `components/`.
2. `types/` — contratos do domínio (preferir tipos gerados do OpenAPI).
3. `services/<feature>.ts` — funções HTTP sobre o `apiClient`.
4. `hooks/use<Feature>Queries.ts` — queries/mutations com keys da fábrica.
5. `hooks/use<Feature>.ts` — o orquestrador (estado, handlers, derivações).
6. `hooks/use<Feature>Columns.ts` — se houver tabela; só geradores de célula.
7. `components/` — subcomponentes apresentacionais + testes ao lado.
8. `index.ts` — barrel com a superfície pública da feature.
9. `src/pages/<area>/<name>/` — container delegador + teste + `index.ts`.
10. Rota em `src/routes/AppRoutes.tsx`.
11. Chaves no dicionário i18n (buscar antes: reutilizar `common.*`, parametrizar com `{{text}}`).
12. Suíte Playwright em `e2e/`.
13. `pnpm test` e `npx tsc --noEmit` verdes; lint limpo.

---

# PARTE III — O contrato entre as duas metades

Aqui mora a maior parte dos bugs de integração. Estes quatro pontos de sincronia são obrigatórios.

### 1. Código de erro → chave de i18n

O backend **nunca** manda texto humano. Manda código:

```
services.py levanta <Entity>NotFoundError(code="error.<entity>_not_found")
    └─► api.py: HTTPException(404, detail="error.<entity>_not_found")
            └─► axios translateError("error.<entity>_not_found")
                    └─► ptbr.json: { "error": { "<entity>_not_found": "..." } }
```

Criou código novo no backend? **A chave de tradução entra no mesmo PR.** Sem isso, o usuário vê fallback.

### 2. Schema → tipo TypeScript

Mudou endpoint, payload, query param ou schema Pydantic:

1. Regenerar a especificação OpenAPI.
2. Rodar a geração do client TypeScript (Orval).
3. Atualizar services/hooks da feature correspondente.
4. **Nunca** manter um tipo manual paralelo ao que o gerador produz.

### 3. Sessão

Cookies HTTPOnly nas duas pontas: backend emite, frontend usa `withCredentials: true` e mantém o
store de cliente *stateless*. Nenhum token em `localStorage`, nenhuma exceção.

### 4. Evento → notificação → UI

```
service do backend: grava evento na outbox; relay publica no Kafka após commit
    └─► tasks.py do módulo de notificações (handler registrado no boot)
            └─► persiste a notificação
                    └─► frontend: polling leve de unread-count (TanStack Query) + store Zustand
```

---

# PARTE IV — Bootstrap de um projeto novo

## 18. O que parametrizar

| Ponto | No BaseTCG | Para generalizar |
|---|---|---|
| Nome do app / logger | `basetcg` | nome do projeto |
| Prefixo da API | `/api/v1` (`settings.API_V1_STR`) | manter versionado |
| Canal de eventos | `basetcg.events.*` | `<app>.events.*` |
| Dicionário i18n | `src/i18n/ptbr.json` | locale do produto |
| Prefixo de tokens CSS | `--sys-*` | manter — é o que torna a proibição de cor arbitrária verificável |
| Módulos backend | `accounts`, `catalog`, `collection`, ... | os domínios do produto novo |
| Schemas lógicos | `accounts.*`, `catalog.*`, ... | um por módulo |
| Portas | 8001 / 3001 / 5433 / 6380 | o que o ambiente pedir |

## 19. Ordem de implantação recomendada

Esta ordem importa: a fundação é o que faz as regras valerem depois, quando o prazo aperta.

1. **Fundação do backend** — `core/` primeiro: `config`, `database` (+`Base`/mixins),
   `repository`, `exceptions`, `facade`, `messaging` (outbox/Kafka/inbox), `security`.
2. **Fundação do frontend** — `api/axios` (+`translateError`), `core/query`, `core/events`,
   `i18n`, tokens em `global.css`, primitivos de `components/common`, `test/test-utils`.
3. **Primeiro módulo vertical ponta a ponta** (normalmente `accounts`): as 6 camadas, o facade, a
   feature slice, a página, os testes. Ele se torna a referência copiada por todos os próximos.
4. **Scaffold** — automatizar a geração das 6 camadas e do feature slice *antes* do módulo nº 3.
5. **Linters com as regras travadas** — Ruff `ANN401` (zero `Any`),
   ESLint `@typescript-eslint/no-explicit-any`, limite de linhas, proibição de import relativo.
   Regra que não é verificada automaticamente é regra que já foi quebrada.
6. **CI local** — pipeline reproduzível na máquina antes de depender do CI remoto.

## 20. Definition of Done (vale para qualquer tarefa)

- [ ] Backend: 6 camadas respeitadas; zero import cruzado entre módulos; imports no topo.
- [ ] Backend: zero `Any`; anotação de tipo em todo parâmetro e retorno.
- [ ] Backend: `services.py` sem SQLAlchemy e sem FastAPI; exceções traduzidas em `api.py`.
- [ ] Backend: status codes via `fastapi.status`; `detail` como código `error.*`/`success.*`.
- [ ] Banco: sem FK física entre schemas; eager loading explícito nas relações carregadas.
- [ ] Frontend: zero string hardcoded; todas as chaves no dicionário i18n.
- [ ] Frontend: zero HTML inline em `cell:`; só geradores de `components/table/cells`.
- [ ] Frontend: zero `any`; zero import relativo `../`; só tokens `var(--sys-*)`.
- [ ] Frontend: nenhum arquivo > 500 linhas; container < 250; 3 camadas aplicadas.
- [ ] Contrato: OpenAPI regenerado e tipos sincronizados; chaves i18n dos códigos novos criadas.
- [ ] Testes: unitários do backend (services com repositório mockado) e do frontend verdes;
      E2E cobrindo happy path e casos de borda.
- [ ] Lint e type check limpos; CI local executado ao final, sequencialmente.
