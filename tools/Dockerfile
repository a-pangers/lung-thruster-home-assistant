FROM ghcr.io/home-assistant/home-assistant:2026.12.3
RUN pip install --no-cache-dir --no-deps pytest-homeassistant-custom-component || true
RUN pip install --no-cache-dir pytest pytest-asyncio pytest-socket pytest-timeout pytest-aiohttp freezegun requests-mock respx syrupy pytest-cov pytest-freezer pytest-github-actions-annotate-failures pytest-picked pytest-sugar pytest-unordered pytest-xdist pydantic paho-mqtt sqlalchemy coverage pipdeptree
ENTRYPOINT []
