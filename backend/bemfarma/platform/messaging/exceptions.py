"""Exceptions of the messaging platform."""


class MessagingError(Exception):
    """Base class for messaging failures."""


class InvalidEventError(MessagingError):
    """A domain event does not follow the event contract (type naming, version)."""


class InvalidEnvelopeError(MessagingError):
    """A consumed record is not a valid event envelope; it cannot be retried successfully."""


class OutboxOutsideTransactionError(MessagingError):
    """Events must be recorded inside the transaction that changes the state they describe."""
