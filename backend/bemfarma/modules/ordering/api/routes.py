"""Routes of the ordering context. Endpoints call the context's services and return coded envelopes."""

from fastapi import APIRouter

router = APIRouter(prefix='/ordering', tags=['ordering'])
