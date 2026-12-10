"""Routes of the compliance context. Endpoints call the context's services and return coded envelopes."""

from fastapi import APIRouter

router = APIRouter(prefix='/compliance', tags=['compliance'])
