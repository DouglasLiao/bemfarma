"""Routes of the notifications context. Endpoints call the context's services and return coded envelopes."""

from fastapi import APIRouter

router = APIRouter(prefix='/notifications', tags=['notifications'])
