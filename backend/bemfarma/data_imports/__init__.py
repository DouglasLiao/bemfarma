"""pandas-based CSV workflows for synthetic study data.

Pipelines profile, clean, and validate CSV files, then hand validated records to the owning
context's public `services.py` commands. They never write to module tables directly.
"""
