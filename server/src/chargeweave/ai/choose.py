"""Which AI model the settings mean."""

import httpx2

from chargeweave.ai.compatible import Compatible
from chargeweave.ai.model import Model
from chargeweave.config import Settings


def model_of(settings: Settings) -> Model | None:
    if settings.ai_url:
        if not settings.ai_model:
            raise ValueError("AI_URL also needs AI_MODEL, the name of a model there.")
        key = settings.ai_key.get_secret_value()
        client = httpx2.AsyncClient(
            base_url=settings.ai_url,
            headers={"Authorization": f"Bearer {key}"} if key else {},
            # Some take long before the first word. The whole answer has a limit of its own.
            timeout=httpx2.Timeout(300, connect=10),
        )
        return Compatible(client, settings.ai_model)
    if key := settings.anthropic_api_key.get_secret_value():
        # Takes two seconds and 60 MB, which only those with a key should pay.
        import anthropic

        from chargeweave.ai.claude import MODEL, Claude

        return Claude(anthropic.AsyncAnthropic(api_key=key), settings.ai_model or MODEL)
    return None
