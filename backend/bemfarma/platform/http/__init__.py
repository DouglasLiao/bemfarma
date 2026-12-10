"""HTTP conventions shared by every context's API: response envelopes and error codes.

Every response body carries a stable `detail` code that the frontend translates:
`success.<context>_<detail>` with a `data` payload, or `error.<context>_<detail>`.
Human-readable text never crosses the HTTP boundary.
"""
