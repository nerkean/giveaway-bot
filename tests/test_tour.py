"""Туториал показывается один раз, а участнику по ссылке не мешает."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "webapp"


async def test_tour_is_shown_once(api):
    assert (await api("GET", "/api/me", 7))[1]["tour"] is True
    assert (await api("POST", "/api/me/tour", 7))[0] == 200
    assert (await api("GET", "/api/me", 7))[1]["tour"] is False
    assert (await api("GET", "/api/me", 8))[1]["tour"] is True
    assert (await api("GET", "/api/me?guest=1", 9))[1]["tour"] is False  # пришёл участвовать по кнопке из канала


async def test_sounds_are_served_and_have_a_source(api):
    sources = (ROOT / "sounds" / "SOURCES.md").read_text(encoding="utf-8")
    for file in (ROOT / "sounds").iterdir():
        if file.suffix == ".md":
            continue
        response = await api.client.get(f"/app/sounds/{file.name}")
        assert response.status == 200 and response.content_type.startswith("audio/")
        assert file.name in sources, "у каждого звука должен быть указан источник и лицензия"
