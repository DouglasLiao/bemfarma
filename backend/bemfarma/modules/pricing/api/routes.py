"""Routes of the pricing context. Endpoints call the context's services and return coded envelopes."""

from fastapi import APIRouter

router = APIRouter(prefix='/pricing', tags=['pricing'])
