"""Concurrency tests against a real PostgreSQL database with independent connections.

Tests here are marked `concurrency` and must use barriers and timeouts, never sleeps alone.
"""
