"""Private persistence models of the payments context.

Models stay private to this module and live in its own PostgreSQL schema.
Other contexts reference them only through UUID soft links (ADR 0013).
"""
