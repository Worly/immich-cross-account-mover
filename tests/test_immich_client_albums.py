import json

import httpx
import respx
from immich_cross_account_mover.immich_client import ImmichClient


def make_client():
    return ImmichClient("http://immich/api", "secret", sleep=lambda _: None)


def search_response(ids, next_page=None):
    return httpx.Response(200, json={
        "albums": {"total": 0, "count": 0, "items": [], "facets": []},
        "assets": {"items": [{"id": i} for i in ids], "count": len(ids), "facets": [], "nextPage": next_page},
    })


@respx.mock
def test_list_album_assets_searches_by_album():
    route = respx.post("http://immich/api/search/metadata").mock(return_value=search_response(["x", "y"]))
    assert [a["id"] for a in make_client().list_album_assets("A1")] == ["x", "y"]
    body = json.loads(route.calls.last.request.content)
    assert body["albumIds"] == ["A1"]
    assert body["page"] == 1


@respx.mock
def test_list_album_assets_follows_every_page():
    route = respx.post("http://immich/api/search/metadata").mock(
        side_effect=[search_response(["x"], next_page="2"), search_response(["y"])]
    )
    assert [a["id"] for a in make_client().list_album_assets("A1")] == ["x", "y"]
    assert [json.loads(c.request.content)["page"] for c in route.calls] == [1, 2]


@respx.mock
def test_list_album_assets_empty_album():
    respx.post("http://immich/api/search/metadata").mock(return_value=search_response([]))
    assert make_client().list_album_assets("A1") == []


@respx.mock
def test_album_contains_true_when_search_finds_asset():
    route = respx.post("http://immich/api/search/metadata").mock(return_value=search_response(["b1"]))
    assert make_client().album_contains("D1", "b1") is True
    body = json.loads(route.calls.last.request.content)
    assert body["albumIds"] == ["D1"]
    assert body["id"] == "b1"


@respx.mock
def test_album_contains_false_when_search_is_empty():
    respx.post("http://immich/api/search/metadata").mock(return_value=search_response([]))
    assert make_client().album_contains("D1", "b1") is False


@respx.mock
def test_resolve_album_id_by_name():
    respx.get("http://immich/api/albums").mock(
        return_value=httpx.Response(200, json=[
            {"id": "A1", "albumName": "Trip"},
            {"id": "A2", "albumName": "Shared"},
        ])
    )
    assert make_client().resolve_album_id("Shared") == "A2"


@respx.mock
def test_resolve_album_id_name_not_found_returns_none():
    respx.get("http://immich/api/albums").mock(return_value=httpx.Response(200, json=[]))
    assert make_client().resolve_album_id("Missing") is None


@respx.mock
def test_resolve_album_id_accepts_uuid_when_present():
    uid = "11111111-1111-1111-1111-111111111111"
    respx.get(f"http://immich/api/albums/{uid}").mock(
        return_value=httpx.Response(200, json={"id": uid})
    )
    assert make_client().resolve_album_id(uid) == uid


@respx.mock
def test_resolve_album_id_uuid_absent_returns_none():
    uid = "11111111-1111-1111-1111-111111111111"
    respx.get(f"http://immich/api/albums/{uid}").mock(return_value=httpx.Response(404))
    assert make_client().resolve_album_id(uid) is None
