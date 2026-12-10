"""Routes of the prescriptions context. Endpoints call the context's services and return coded envelopes."""

from fastapi import APIRouter

router = APIRouter(prefix='/prescriptions', tags=['prescriptions'])
