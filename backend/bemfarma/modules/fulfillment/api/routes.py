"""Routes of the fulfillment context. Endpoints call the context's services and return coded envelopes."""

from fastapi import APIRouter

router = APIRouter(prefix='/fulfillment', tags=['fulfillment'])
