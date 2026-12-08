"""Reference videos for reference-to-video renders (MiniMax H3 Max on Foundry).

Each upload is checked (2-15 s), re-encoded to a compact H.264 MP4 so it can be
sent inline as a data URI, and stored under an id. A single clip request then
names up to three ids; their combined length must stay within 15 s.
"""

from __future__ import annotations

import json
import re
import shutil
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from .config import (
    OUTPUT_DIR,
    REFERENCE_VIDEO_MAX_COUNT,
    REFERENCE_VIDEO_MAX_SECONDS,
    REFERENCE_VIDEO_MAX_SIDE,
    REFERENCE_VIDEO_MAX_TOTAL_SECONDS,
    REFERENCE_VIDEO_MIN_SECONDS,
    REFERENCE_VIDEO_PROVIDERS,
    FAL_MODELS,
)
from .utils import run_subprocess

REFERENCE_VIDEO_DIR = OUTPUT_DIR / "uploads" / "reference_videos"
_ID_PATTERN = re.compile(r"^[0-9a-f]{32}$")
# Containers are not exact about length; allow a little slack at the limits.
_TOLERANCE_SECONDS = 0.05


class ReferenceVideoError(ValueError):
    """A reference video that cannot be used; the message is shown to the user."""


@dataclass(frozen=True)
class ReferenceVideo:
    id: str
    path: Path
    duration_seconds: float
    filename: str


async def probe_duration(path: Path) -> float:
    try:
        stdout, _ = await run_subprocess(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(path),
            ],
            timeout_seconds=60,
        )
        return float(stdout.strip())
    except Exception as exc:  # ffprobe failure or no duration: not a usable video
        raise ReferenceVideoError("That file is not a video we can read.") from exc


def _check_length(duration: float, filename: str) -> None:
    if duration < REFERENCE_VIDEO_MIN_SECONDS - _TOLERANCE_SECONDS:
        raise ReferenceVideoError(
            f"{filename} is {duration:.1f}s; reference videos must be at least {REFERENCE_VIDEO_MIN_SECONDS:g}s."
        )
    if duration > REFERENCE_VIDEO_MAX_SECONDS + _TOLERANCE_SECONDS:
        raise ReferenceVideoError(
            f"{filename} is {duration:.1f}s; reference videos can be at most {REFERENCE_VIDEO_MAX_SECONDS:g}s. "
            "Trim it and upload again."
        )


def _encode_command(source: Path, destination: Path) -> list[str]:
    side = REFERENCE_VIDEO_MAX_SIDE
    # Fit the longer side within `side` without upscaling; -2 keeps dimensions even.
    scale = (
        f"scale='if(gte(iw,ih),min({side},iw),-2)':'if(gte(iw,ih),-2,min({side},ih))'"
    )
    return [
        "ffmpeg",
        "-y",
        "-i",
        str(source),
        "-map",
        "0:v:0",
        "-map",
        "0:a:0?",
        "-vf",
        scale,
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "26",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "96k",
        "-movflags",
        "+faststart",
        str(destination),
    ]


def _sidecar(video_id: str) -> Path:
    return REFERENCE_VIDEO_DIR / f"{video_id}.json"


async def store_reference_video(upload_path: Path, filename: str) -> ReferenceVideo:
    """Check an uploaded file, re-encode it, and keep it under a new id. The upload is removed."""

    try:
        _check_length(await probe_duration(upload_path), filename)
        video_id = uuid.uuid4().hex
        REFERENCE_VIDEO_DIR.mkdir(parents=True, exist_ok=True)
        destination = REFERENCE_VIDEO_DIR / f"{video_id}.mp4"
        try:
            await run_subprocess(_encode_command(upload_path, destination), timeout_seconds=300)
        except Exception as exc:
            destination.unlink(missing_ok=True)
            raise ReferenceVideoError(f"{filename} could not be converted; try another video.") from exc
        duration = await probe_duration(destination)
        _check_length(duration, filename)
        _sidecar(video_id).write_text(
            json.dumps({"filename": filename, "duration_seconds": duration}), encoding="utf-8"
        )
        return ReferenceVideo(id=video_id, path=destination, duration_seconds=duration, filename=filename)
    finally:
        upload_path.unlink(missing_ok=True)


def load_reference_video(video_id: str) -> ReferenceVideo:
    if not _ID_PATTERN.match(video_id or ""):
        raise ReferenceVideoError("Unknown reference video.")
    path = REFERENCE_VIDEO_DIR / f"{video_id}.mp4"
    sidecar = _sidecar(video_id)
    if not path.is_file() or not sidecar.is_file():
        raise ReferenceVideoError("A reference video is no longer available; upload it again.")
    meta = json.loads(sidecar.read_text(encoding="utf-8"))
    return ReferenceVideo(
        id=video_id,
        path=path,
        duration_seconds=float(meta.get("duration_seconds", 0.0)),
        filename=str(meta.get("filename") or f"{video_id}.mp4"),
    )


def resolve_reference_videos(video_ids: Sequence[str], provider: str) -> list[ReferenceVideo]:
    """The stored videos for a request, checked against the model and the limits."""

    if not video_ids:
        return []
    if provider not in REFERENCE_VIDEO_PROVIDERS:
        supported = ", ".join(FAL_MODELS[name].label for name in REFERENCE_VIDEO_PROVIDERS)
        raise ReferenceVideoError(f"Reference videos need {supported}.")
    if len(video_ids) > REFERENCE_VIDEO_MAX_COUNT:
        raise ReferenceVideoError(f"Use at most {REFERENCE_VIDEO_MAX_COUNT} reference videos.")
    if len(set(video_ids)) != len(video_ids):
        raise ReferenceVideoError("The same reference video was added twice.")
    videos = [load_reference_video(video_id) for video_id in video_ids]
    total = sum(video.duration_seconds for video in videos)
    if total > REFERENCE_VIDEO_MAX_TOTAL_SECONDS + _TOLERANCE_SECONDS:
        raise ReferenceVideoError(
            f"The reference videos add up to {total:.1f}s; together they can be at most "
            f"{REFERENCE_VIDEO_MAX_TOTAL_SECONDS:g}s."
        )
    return videos


def copy_into_job(videos: Sequence[ReferenceVideo], job_dir: Path) -> list[Path]:
    """Copies the videos into the job folder so the job keeps them after uploads are cleaned up."""

    paths: list[Path] = []
    for index, video in enumerate(videos, start=1):
        destination = job_dir / f"reference_video_{index}.mp4"
        shutil.copyfile(video.path, destination)
        paths.append(destination)
    return paths


__all__ = [
    "REFERENCE_VIDEO_DIR",
    "ReferenceVideo",
    "ReferenceVideoError",
    "copy_into_job",
    "load_reference_video",
    "probe_duration",
    "resolve_reference_videos",
    "store_reference_video",
]
