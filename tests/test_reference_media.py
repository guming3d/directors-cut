from __future__ import annotations

import asyncio
import json
import shutil
import subprocess

import httpx
import pytest
from pydantic import ValidationError

from backend import fal, reference_media
from backend.config import FAL_MODELS
from backend.fal import FalAPIError
from backend.models import SingleVideoPayload
from backend.reference_media import ReferenceVideoError

pytestmark = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs ffmpeg")


@pytest.fixture(autouse=True)
def _reference_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(reference_media, "REFERENCE_VIDEO_DIR", tmp_path / "refs")


def _clip(path, seconds):
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc=size=320x240:rate=10:duration={seconds}",
         "-pix_fmt", "yuv420p", str(path)],
        check=True,
    )
    return path


def _stored(video_id, seconds):
    """A stored reference video without the cost of encoding one."""

    directory = reference_media.REFERENCE_VIDEO_DIR
    directory.mkdir(parents=True, exist_ok=True)
    (directory / f"{video_id}.mp4").write_bytes(b"mp4")
    (directory / f"{video_id}.json").write_text(json.dumps({"filename": f"{video_id}.mp4", "duration_seconds": seconds}))
    return video_id


# Uploads --------------------------------------------------------------------


def test_store_keeps_a_valid_clip_with_its_length(tmp_path):
    video = asyncio.run(reference_media.store_reference_video(_clip(tmp_path / "in.mp4", 3), "walk.mp4"))

    assert (video.path.is_file(), round(video.duration_seconds)) == (True, 3)


def test_store_removes_the_raw_upload(tmp_path):
    upload = _clip(tmp_path / "in.mp4", 3)

    asyncio.run(reference_media.store_reference_video(upload, "walk.mp4"))

    assert not upload.exists()


def test_store_rejects_a_clip_under_two_seconds(tmp_path):
    with pytest.raises(ReferenceVideoError, match="at least 2s"):
        asyncio.run(reference_media.store_reference_video(_clip(tmp_path / "in.mp4", 1), "short.mp4"))


def test_store_rejects_a_clip_over_fifteen_seconds(tmp_path):
    with pytest.raises(ReferenceVideoError, match="at most 15s"):
        asyncio.run(reference_media.store_reference_video(_clip(tmp_path / "in.mp4", 16), "long.mp4"))


def test_store_rejects_a_file_that_is_not_a_video(tmp_path):
    upload = tmp_path / "notes.mp4"
    upload.write_text("not a video")

    with pytest.raises(ReferenceVideoError, match="not a video"):
        asyncio.run(reference_media.store_reference_video(upload, "notes.mp4"))


# Request checks -------------------------------------------------------------


def test_resolve_returns_the_stored_videos():
    videos = reference_media.resolve_reference_videos([_stored("a" * 32, 5), _stored("b" * 32, 6)], "fal-minimax-h3-max")

    assert [video.duration_seconds for video in videos] == [5, 6]


def test_resolve_rejects_other_models():
    with pytest.raises(ReferenceVideoError, match="MiniMax H3 Max"):
        reference_media.resolve_reference_videos([_stored("a" * 32, 5)], "fal-kling-v3-pro")


def test_resolve_rejects_more_than_three_videos():
    ids = [_stored(char * 32, 3) for char in "abcd"]

    with pytest.raises(ReferenceVideoError, match="at most 3"):
        reference_media.resolve_reference_videos(ids, "fal-minimax-h3-max")


def test_resolve_rejects_more_than_fifteen_seconds_combined():
    ids = [_stored("a" * 32, 8), _stored("b" * 32, 8)]

    with pytest.raises(ReferenceVideoError, match="16.0s"):
        reference_media.resolve_reference_videos(ids, "fal-minimax-h3-max")


def test_resolve_rejects_the_same_video_twice():
    video_id = _stored("a" * 32, 4)

    with pytest.raises(ReferenceVideoError, match="twice"):
        reference_media.resolve_reference_videos([video_id, video_id], "fal-minimax-h3-max")


def test_resolve_rejects_an_unknown_id():
    with pytest.raises(ReferenceVideoError):
        reference_media.resolve_reference_videos(["../../etc/passwd"], "fal-minimax-h3-max")


def test_copy_into_job_keeps_the_videos_with_the_job(tmp_path):
    videos = reference_media.resolve_reference_videos([_stored("a" * 32, 5)], "fal-minimax-h3-max")

    paths = reference_media.copy_into_job(videos, tmp_path)

    assert [path.name for path in paths] == ["reference_video_1.mp4"]


# Single clip request --------------------------------------------------------


def test_payload_rejects_reference_videos_for_other_models():
    with pytest.raises(ValidationError, match="MiniMax H3 Max"):
        SingleVideoPayload(prompt="A cat.", video_provider="fal-kling-v3-pro", duration=4, referenceVideoIds=["a" * 32])


def test_payload_accepts_reference_videos_for_minimax_h3_max():
    payload = SingleVideoPayload(
        prompt="A cat.", video_provider="fal-minimax-h3-max", duration=4, referenceVideoIds=["a" * 32]
    )

    assert payload.reference_video_ids == ["a" * 32]


# Fal request ----------------------------------------------------------------


def test_only_minimax_h3_max_has_a_reference_route():
    assert [name for name, spec in FAL_MODELS.items() if spec.reference_to_video_path] == ["fal-minimax-h3-max"]


def test_payload_carries_reference_videos():
    payload = fal.build_fal_payload(
        FAL_MODELS["fal-minimax-h3-max"],
        prompt_text="x",
        duration_seconds=4,
        resolution="720x1280",
        reference_video_urls=["data:video/mp4;base64,AA"],
    )

    assert payload["reference_video_urls"] == ["data:video/mp4;base64,AA"]


def test_logs_omit_inline_reference_videos():
    logged = fal._loggable_payload(
        {"reference_video_urls": ["data:video/mp4;base64," + "A" * 300]}, FAL_MODELS["fal-minimax-h3-max"]
    )

    assert "base64" not in json.dumps(logged)


@pytest.mark.asyncio
async def test_render_uses_the_reference_route(tmp_path, monkeypatch):
    monkeypatch.setattr(fal, "FOUNDRY_FAL_ENDPOINT", "https://foundry.example")
    monkeypatch.setattr(fal, "FOUNDRY_FAL_AUTH", "key")
    monkeypatch.setattr(fal, "FOUNDRY_FAL_API_KEY", "k")
    monkeypatch.setattr(fal, "FAL_POLL_INTERVAL_SECONDS", 0)
    submits: list[httpx.Request] = []
    asset = "https://foundry.example/providers/falai/v1/assets/r/a"

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            submits.append(request)
            return httpx.Response(200, json={"request_id": "r"})
        if str(request.url) == asset:
            return httpx.Response(200, content=b"mp4")
        if str(request.url).endswith("/status"):
            return httpx.Response(200, json={"status": "COMPLETED"})
        return httpx.Response(200, json={"video": {"url": asset}})

    real_client = httpx.AsyncClient
    monkeypatch.setattr(
        fal.httpx, "AsyncClient", lambda *a, **k: real_client(*a, **{**k, "transport": httpx.MockTransport(handler)})
    )
    reference = tmp_path / "ref.mp4"
    reference.write_bytes(b"clip")

    await fal.render_fal_clip(
        provider="fal-minimax-h3-max",
        prompt_text="x",
        duration_seconds=4,
        resolution="720x1280",
        output_path=tmp_path / "out.mp4",
        reference_video_paths=[str(reference)],
    )

    body = json.loads(submits[0].content)
    assert (str(submits[0].url).endswith("/minimax/h3-max/reference-to-video"), body["reference_video_urls"][0][:22]) == (
        True,
        "data:video/mp4;base64,",
    )


@pytest.mark.asyncio
async def test_render_refuses_reference_videos_for_other_models(tmp_path):
    with pytest.raises(FalAPIError, match="does not take reference videos"):
        await fal.render_fal_clip(
            provider="fal-kling-v3-pro",
            prompt_text="x",
            duration_seconds=4,
            resolution="720x1280",
            output_path=tmp_path / "out.mp4",
            reference_video_paths=[str(tmp_path / "ref.mp4")],
        )


# Upload endpoint --------------------------------------------------------------


def _upload(client, path, content_type="video/mp4"):
    with path.open("rb") as handle:
        return client.post("/api/reference-videos", files={"file": (path.name, handle, content_type)})


@pytest.fixture
def api_client(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from backend import api

    monkeypatch.setenv("SORA_WORKFLOW_REQUIRE_AUTH", "0")
    monkeypatch.setattr(api, "REFERENCE_VIDEO_DIR", reference_media.REFERENCE_VIDEO_DIR)
    with TestClient(api.fastapi_app) as client:
        yield client


def test_upload_returns_an_id_and_the_clip_length(tmp_path, api_client):
    response = _upload(api_client, _clip(tmp_path / "walk.mp4", 3))

    body = response.json()
    assert (response.status_code, len(body["id"]), round(body["duration_seconds"])) == (200, 32, 3)


def test_upload_explains_why_a_clip_is_too_short(tmp_path, api_client):
    response = _upload(api_client, _clip(tmp_path / "blink.mp4", 1))

    assert (response.status_code, "at least 2s" in response.json()["detail"]) == (400, True)


def test_upload_refuses_files_that_are_not_videos(tmp_path, api_client):
    path = tmp_path / "notes.txt"
    path.write_text("hello")

    assert _upload(api_client, path, content_type="text/plain").status_code == 400
