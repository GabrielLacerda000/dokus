"""``GET /api/limits`` states the limits the server applies to an upload."""


async def test_the_limits_default_to_10_mb_and_60_000_characters(client):
    response = await client.get("/api/limits")

    assert response.status_code == 200
    assert response.json() == {
        "max_bytes": 10 * 1024 * 1024,
        "max_characters": 60_000,
        "budget_exhausted": False,
    }


async def test_the_limits_are_the_configured_ones(client):
    settings = client._transport.app.state.settings
    settings.max_upload_bytes = 2048
    settings.max_document_chars = 500

    response = await client.get("/api/limits")

    assert response.json() == {"max_bytes": 2048, "max_characters": 500, "budget_exhausted": False}
