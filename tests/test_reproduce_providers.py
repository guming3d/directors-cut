from __future__ import annotations

from pathlib import Path

import pytest
import pytest_asyncio

from backend import reproduce, reproduce_store
from backend.fal import FalRenderResult
from backend.models import ReproduceSegmentVersion, VideoInsightSegment, VideoReproduceSegment
from backend.stores import VideoReproduceJobStore


def _insight(start: float, end: float) -> VideoInsightSegment:
    return VideoInsightSegment(
        segment_id="seg-001",
        label="Shot",
        start=f"PT{start}S",
        end=f"PT{end}S",
        summary="A shot",
        tags=[],
        start_seconds=start,
        end_seconds=end,
    )


# Clip lengths ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("provider", "segment_seconds", "expected"),
    [
        ("kling", 2.0, 5),
        ("fal-kling-v3-pro", 3.2, 4),
        ("fal-kling-v3-pro", 4.5, 5),
        ("fal-ltx-2.5-pro", 2.0, 6),
        ("fal-minimax-h3-max", 4.5, 6),
    ],
)
def test_render_duration_is_the_shortest_clip_covering_the_segment(provider, segment_seconds, expected):
    assert reproduce._render_duration(provider, segment_seconds) == expected


def test_fal_kling_segments_render_at_four_seconds_when_short():
    states = reproduce._build_segment_states([_insight(0.0, 12.0)], 12.0, video_provider="fal-kling-v3-pro")

    assert [s.kling_duration_seconds for s in states] == [5, 5, 4]


def test_ltx_segments_are_cut_at_its_six_second_minimum():
    states = reproduce._build_segment_states([_insight(0.0, 12.0)], 12.0, video_provider="fal-ltx-2.5-pro")

    assert [(s.duration_seconds, s.kling_duration_seconds) for s in states] == [(6.0, 6), (6.0, 6)]


def test_kling_segments_keep_five_second_chunks():
    states = reproduce._build_segment_states([_insight(0.0, 12.0)], 12.0)

    assert [s.duration_seconds for s in states] == pytest.approx([5.0, 5.0, 2.0])


# Stored jobs ----------------------------------------------------------------


def test_jobs_stored_before_the_setting_are_kling():
    state = reproduce_store._reproduce_job_from_record({"job_id": "old", "filename": "a.mp4"})

    assert state.video_provider == "kling"


def test_stored_fal_provider_is_kept():
    state = reproduce_store._reproduce_job_from_record(
        {"job_id": "new", "filename": "a.mp4", "video_provider": "fal-minimax-h3-max"}
    )

    assert state.video_provider == "fal-minimax-h3-max"


# Rendering ------------------------------------------------------------------


@pytest_asyncio.fixture
async def fal_segment(tmp_path, monkeypatch):
    """A one-segment job on a fresh in-memory store, with the Fal render stubbed."""

    store = VideoReproduceJobStore()
    monkeypatch.setattr(reproduce, "VIDEO_REPRODUCE_STORE", store)
    job_id = "job-fal"
    await store.create_job(job_id, "clip.mp4", "video/mp4", None, 1, "original", "opencv", "start_end", "fal-ltx-2.5-pro")
    start, end = tmp_path / "start.png", tmp_path / "end.png"
    segment = VideoReproduceSegment(
        order=1,
        label="Segment 1",
        description="desc",
        start_seconds=0.0,
        end_seconds=4.0,
        duration_seconds=4.0,
        kling_duration_seconds=6,
        start_frame_path=str(start),
        end_frame_path=str(end),
    )
    await store.set_segments(job_id, [segment], source="test")
    version = ReproduceSegmentVersion(version_id="v1", prompt="make video")
    await store.add_segment_version(job_id, 1, version)

    calls: list[dict] = []

    async def fake_render(**kwargs):
        calls.append(kwargs)
        Path(kwargs["output_path"]).write_bytes(b"mp4")
        return FalRenderResult(
            provider=kwargs["provider"],
            request_id="req-9",
            endpoint="https://foundry/providers/falai/v1/lightricks/ltx-2.5/image-to-video/pro",
            request_payload={},
            final_response={},
            video_url="https://foundry/asset",
            status="COMPLETED",
        )

    monkeypatch.setattr(reproduce, "render_fal_clip", fake_render)
    return store, job_id, segment, version, calls, tmp_path


async def _run(fal_segment, use_tail_reference=True):
    store, job_id, segment, version, calls, tmp_path = fal_segment
    return await reproduce._run_segment_version(
        job_id, segment, version, "make video", tmp_path / "out.mp4", "720x1280", use_tail_reference, "fal-ltx-2.5-pro"
    )


@pytest.mark.asyncio
async def test_fal_segment_renders_through_the_jobs_model(fal_segment):
    await _run(fal_segment)

    calls = fal_segment[4]
    assert (calls[0]["provider"], calls[0]["duration_seconds"]) == ("fal-ltx-2.5-pro", 6)


@pytest.mark.asyncio
async def test_fal_segment_sends_start_and_end_frames(fal_segment):
    await _run(fal_segment)

    call, segment = fal_segment[4][0], fal_segment[2]
    assert (call["primary_image_path"], call["tail_image_path"]) == (segment.start_frame_path, segment.end_frame_path)


@pytest.mark.asyncio
async def test_fal_segment_skips_end_frame_in_start_only_mode(fal_segment):
    await _run(fal_segment, use_tail_reference=False)

    assert fal_segment[4][0]["tail_image_path"] is None


@pytest.mark.asyncio
async def test_fal_segment_turns_off_generated_audio(fal_segment):
    await _run(fal_segment)

    assert fal_segment[4][0]["generate_audio"] is False


@pytest.mark.asyncio
async def test_fal_segment_records_the_request_id(fal_segment):
    order, success, error = await _run(fal_segment)

    store, job_id = fal_segment[0], fal_segment[1]
    state = await store.get_job_state(job_id)
    assert (success, state.segments[0].versions[0].task_id) == (True, "req-9")
