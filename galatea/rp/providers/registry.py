from __future__ import annotations

from galatea.rp.providers.base import RPProvider
from galatea.rp.providers.local_template import LocalTemplateProvider


_PROVIDER_FACTORIES = {
    "local": LocalTemplateProvider,
}


def create_provider(provider_key: str) -> RPProvider:
    """Create an RP provider by stable key; new providers can be registered here."""
    factory = _PROVIDER_FACTORIES.get(provider_key)
    if factory is None:
        raise ValueError(f"Unknown RP provider: {provider_key}")
    return factory()
