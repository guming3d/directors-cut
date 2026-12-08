"""Shared configuration, constants, and client helpers for the Sora workflow."""

from __future__ import annotations

import asyncio
import logging
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Awaitable, Callable, Optional

from dotenv import load_dotenv
from openai import AsyncOpenAI, AzureOpenAI, OpenAI
from PIL import Image

# Base paths
ROOT = Path(__file__).resolve().parent.parent
load_dotenv(override=True)
SCRIPT_PATH = ROOT / "Chapters" / "video_script.txt"
OUTPUT_DIR = ROOT / "output"
PROMPTS_DIR = OUTPUT_DIR / "prompts"
SCENES_DIR = OUTPUT_DIR / "scenes"
FINAL_VIDEO_PATH = OUTPUT_DIR / "sora_story_compilation.mp4"
SORA_CLIENT = ROOT / "backend" / "sora-openai-client.py"
TMP_DIR = OUTPUT_DIR / "tmp"
SINGLE_VIDEO_JOBS_DIR = OUTPUT_DIR / "single_videos"
VIDEO_INSIGHT_JOBS_DIR = OUTPUT_DIR / "video_insights"
VIDEO_REPRODUCE_JOBS_DIR = OUTPUT_DIR / "video_reproduce"
WORKFLOW_DB_PATH = OUTPUT_DIR / "db" / "workflow_jobs.json"
SINGLE_VIDEO_DB_PATH = OUTPUT_DIR / "db" / "single_video_jobs.json"
VIDEO_INSIGHT_DB_PATH = OUTPUT_DIR / "db" / "video_insight_jobs.json"
VIDEO_REPRODUCE_DB_PATH = OUTPUT_DIR / "db" / "video_reproduce_jobs.json"
SCENE_IMAGE_DIR = ROOT / "scene_start_screen"

# Static assets & patterns
DEFAULT_SORA_RESOLUTION = "720x1280"
SORA_CLIP_DURATION_SECONDS = 8
SORA_PROMPT_GUIDE_URL = "https://cookbook.openai.com/examples/sora/sora2_prompting_guide"
STATIC_URL_PREFIX = "/static"
SCENE_IMAGE_PATTERN = re.compile(r"scene0*(\d+)\.(?:png|jpe?g)$", re.IGNORECASE)
SCENE_TAIL_PATTERN = re.compile(r"scene0*(\d+)_tail\.(?:png|jpe?g)$", re.IGNORECASE)
DATA_URL_PATTERN = re.compile(r"^data:(?P<mime>[\w/+.-]+);base64,(?P<data>.+)$", re.IGNORECASE)
RESOLUTION_PATTERN = re.compile(r"^\d+x\d+$")
HEADER_PATTERN = re.compile(r"^\*\*\s*(Scene\s+(\d+)[^*]*)\*\*$", re.IGNORECASE)
SCENE_IMAGE_SIZE = (720, 1280)
try:
    SCENE_IMAGE_RESAMPLE = Image.Resampling.LANCZOS  # type: ignore[attr-defined]
except AttributeError:  # pragma: no cover - Pillow < 10 fallback
    SCENE_IMAGE_RESAMPLE = Image.LANCZOS

UVICORN_LOGGER_NAMES = (
    "uvicorn",
    "uvicorn.error",
    "uvicorn.access",
    "uvicorn.asgi",
)


def _quiet_uvicorn_logs() -> None:
    """Force uvicorn loggers to WARNING to suppress noisy INFO output."""

    for name in UVICORN_LOGGER_NAMES:
        uvicorn_logger = logging.getLogger(name)
        uvicorn_logger.setLevel(logging.WARNING)

try:
    SORA_BLOCK_RETRIES = max(1, int(os.getenv("SORA_BLOCK_RETRIES", "3")))
except ValueError:  # pragma: no cover - defensive fallback
    SORA_BLOCK_RETRIES = 3

try:
    _reproduce_threads = int(os.getenv("REPRODUCE_THREADS", "3"))
except ValueError:
    _reproduce_threads = 3
REPRODUCE_DEFAULT_THREADS = max(1, _reproduce_threads)

try:
    _segment_frame_samples = int(os.getenv("REPRODUCE_SEGMENT_FRAME_SAMPLES", "5"))
except ValueError:
    _segment_frame_samples = 5
REPRODUCE_SEGMENT_FRAME_SAMPLES = max(0, _segment_frame_samples)

SUPPORTED_REPRODUCE_REFERENCE_MODES = ("start_end", "start_only")
_reference_mode_env = (os.getenv("REPRODUCE_REFERENCE_MODE") or "start_end").strip().lower()
DEFAULT_REPRODUCE_REFERENCE_MODE = (
    _reference_mode_env if _reference_mode_env in SUPPORTED_REPRODUCE_REFERENCE_MODES else "start_end"
)

# Fal video models deployed in Microsoft Foundry. They are called through the
# resource's provider-native route, <endpoint>/providers/falai/v1/<route>/...,
# not the OpenAI /videos API (which rejects them with HTTP 500).
@dataclass(frozen=True)
class FalModelSpec:
    label: str
    # Foundry deployment name, sent as "model" in every request body.
    deployment: str
    # Route that owns requests/{id} status and result lookups.
    queue_route: str
    text_to_video_path: str
    image_to_video_path: str
    # Request field that carries the start image on image-to-video.
    image_field: str
    # Durations the app offers; each model's API accepts a different range.
    durations: tuple[int, ...]
    family: str  # "kling", "ltx", or "minimax": selects the request shape
    # Request field for an optional end frame on image-to-video.
    end_image_field: str = "end_image_url"
    # Route that accepts reference videos (MiniMax H3 Max only); None when unsupported.
    reference_to_video_path: str | None = None


def _durations_env(name: str, default: tuple[int, ...], accepted: tuple[int, ...]) -> tuple[int, ...]:
    """Durations from a comma list such as "4,8", limited to what the model accepts."""

    raw = (os.getenv(name) or "").strip()
    if not raw:
        return default
    try:
        values = sorted({int(part) for part in raw.split(",") if part.strip()})
    except ValueError:
        return default
    allowed = tuple(value for value in values if value in accepted)
    return allowed or default


# Accepted ranges come from each route's request validation (2026-11):
# Kling V3 Pro 3-15 s, LTX 2.5 Pro 6/8/10 s, MiniMax H3 0.92-15 s.
_KLING_V3_SECONDS = tuple(range(3, 16))
_LTX_SECONDS = (6, 8, 10)
_MINIMAX_SECONDS = tuple(range(1, 16))
FAL_MODELS: dict[str, FalModelSpec] = {
    "fal-kling-v3-pro": FalModelSpec(
        label="Kling V3 Pro (Foundry)",
        deployment=os.getenv("FAL_KLING_V3_PRO_DEPLOYMENT") or "Fal-Kling-V3-Pro",
        queue_route="kling/v3/pro",
        text_to_video_path="kling/v3/pro/text-to-video",
        image_to_video_path="kling/v3/pro/image-to-video",
        image_field="start_image_url",
        durations=_durations_env("FAL_KLING_V3_PRO_DURATIONS", (4, 5, 8, 10), _KLING_V3_SECONDS),
        family="kling",
    ),
    "fal-ltx-2.5-pro": FalModelSpec(
        label="LTX 2.5 Pro (Foundry)",
        deployment=os.getenv("FAL_LTX_2_5_PRO_DEPLOYMENT") or "Fal-LTX-2.5-Pro",
        queue_route="lightricks/ltx-2.5",
        text_to_video_path="lightricks/ltx-2.5/text-to-video/pro",
        image_to_video_path="lightricks/ltx-2.5/image-to-video/pro",
        image_field="image_url",
        # 6 s is the shortest clip LTX 2.5 renders.
        durations=_durations_env("FAL_LTX_2_5_PRO_DURATIONS", (6, 8, 10), _LTX_SECONDS),
        family="ltx",
    ),
    "fal-minimax-h3-max": FalModelSpec(
        label="MiniMax H3 Max (Foundry)",
        deployment=os.getenv("FAL_MINIMAX_H3_MAX_DEPLOYMENT") or "Fal-MiniMax-H3-Max",
        queue_route="minimax/h3-max",
        text_to_video_path="minimax/h3-max/text-to-video",
        image_to_video_path="minimax/h3-max/image-to-video",
        image_field="image_url",
        durations=_durations_env("FAL_MINIMAX_H3_MAX_DURATIONS", (4, 6, 8, 10), _MINIMAX_SECONDS),
        family="minimax",
        reference_to_video_path="minimax/h3-max/reference-to-video",
    ),
    "fal-minimax-h3-max-turbo": FalModelSpec(
        label="MiniMax H3 Max Turbo (Foundry)",
        deployment=os.getenv("FAL_MINIMAX_H3_MAX_TURBO_DEPLOYMENT") or "Fal-MiniMax-H3-Max-Turbo",
        queue_route="minimax/h3-max-turbo",
        text_to_video_path="minimax/h3-max-turbo/text-to-video",
        image_to_video_path="minimax/h3-max-turbo/image-to-video",
        image_field="image_url",
        durations=_durations_env("FAL_MINIMAX_H3_MAX_TURBO_DURATIONS", (4, 6, 8, 10), _MINIMAX_SECONDS),
        family="minimax",
    ),
}
FAL_VIDEO_PROVIDERS = tuple(FAL_MODELS)
# Models that take reference videos alongside the prompt.
REFERENCE_VIDEO_PROVIDERS = tuple(
    provider for provider, spec in FAL_MODELS.items() if spec.reference_to_video_path
)


# Video provider defaults
SUPPORTED_VIDEO_PROVIDERS = ("sora2", "kling", "jimeng", "seedance", *FAL_VIDEO_PROVIDERS)
# Kling V3 Pro on Microsoft Foundry unless VIDEO_PROVIDER says otherwise.
FALLBACK_VIDEO_PROVIDER = "fal-kling-v3-pro"
_provider_env = (os.getenv("VIDEO_PROVIDER") or FALLBACK_VIDEO_PROVIDER).strip().lower()
DEFAULT_VIDEO_PROVIDER = _provider_env if _provider_env in SUPPORTED_VIDEO_PROVIDERS else FALLBACK_VIDEO_PROVIDER
# Jobs stored before jobs recorded their provider were rendered with Sora 2.
LEGACY_VIDEO_PROVIDER = "sora2"
SORA_ALLOWED_DURATIONS = (4, 8, 12)
KLING_ALLOWED_DURATIONS = (5, 10)
JIMENG_ALLOWED_DURATIONS = (5, 10)
# Seedance bills per generated second; 4s is the cheapest option for trials.
SEEDANCE_ALLOWED_DURATIONS = (4, 5, 8, 10, 12)

# Image generation provider defaults
SUPPORTED_IMAGE_GENERATORS = ("gpt-image-2.5", "kling", "original")
# Jobs stored before the GPT Image 2.5 switch reference the old generator name.
LEGACY_IMAGE_GENERATOR_ALIASES = {"gpt-image-1": "gpt-image-2.5"}


def normalize_image_generator(value: Optional[str], default: str = "gpt-image-2.5") -> str:
    lowered = (value or "").strip().lower()
    lowered = LEGACY_IMAGE_GENERATOR_ALIASES.get(lowered, lowered)
    return lowered if lowered in SUPPORTED_IMAGE_GENERATORS else default


DEFAULT_IMAGE_GENERATOR = normalize_image_generator(os.getenv("REPRODUCE_IMAGE_GENERATOR"))

# Video reproduce renders each segment from its start (and optionally end)
# frame, which native Kling and the Fal models support.
SUPPORTED_REPRODUCE_VIDEO_PROVIDERS = ("kling", *FAL_VIDEO_PROVIDERS)
_reproduce_provider_env = (os.getenv("REPRODUCE_VIDEO_PROVIDER") or FALLBACK_VIDEO_PROVIDER).strip().lower()
DEFAULT_REPRODUCE_VIDEO_PROVIDER = (
    _reproduce_provider_env
    if _reproduce_provider_env in SUPPORTED_REPRODUCE_VIDEO_PROVIDERS
    else FALLBACK_VIDEO_PROVIDER
)


def normalize_reproduce_video_provider(value: Optional[str]) -> str:
    """Reproduce provider; jobs stored before the setting existed were Kling."""

    lowered = (value or "").strip().lower()
    if not lowered:
        return "kling"
    return lowered if lowered in SUPPORTED_REPRODUCE_VIDEO_PROVIDERS else DEFAULT_REPRODUCE_VIDEO_PROVIDER


# Video reproduce segmentation defaults
SUPPORTED_REPRODUCE_SEGMENTERS = ("content_understanding", "opencv")
_segmentation_env = (os.getenv("REPRODUCE_SEGMENTATION_BACKEND") or "content_understanding").strip().lower()
DEFAULT_REPRODUCE_SEGMENTATION = (
    _segmentation_env if _segmentation_env in SUPPORTED_REPRODUCE_SEGMENTERS else "content_understanding"
)


def normalize_video_provider(value: Optional[str]) -> str:
    if not value:
        return DEFAULT_VIDEO_PROVIDER
    lowered = value.strip().lower()
    if lowered not in SUPPORTED_VIDEO_PROVIDERS:
        return DEFAULT_VIDEO_PROVIDER
    return lowered


def allowed_durations_for_provider(value: Optional[str]) -> tuple[int, ...]:
    provider = normalize_video_provider(value)
    if provider == "kling":
        return KLING_ALLOWED_DURATIONS
    if provider == "jimeng":
        return JIMENG_ALLOWED_DURATIONS
    if provider == "seedance":
        return SEEDANCE_ALLOWED_DURATIONS
    if provider in FAL_MODELS:
        return FAL_MODELS[provider].durations
    return SORA_ALLOWED_DURATIONS


# Kling configuration
def _float_env(name: str, default: str) -> float:
    try:
        return float(os.getenv(name, default))
    except (TypeError, ValueError):
        return float(default)


try:
    _sora_transient_retries = int(os.getenv("SORA_TRANSIENT_RETRIES", "4"))
except ValueError:
    _sora_transient_retries = 4
SORA_TRANSIENT_RETRIES = max(1, _sora_transient_retries)
SORA_RETRY_BASE_DELAY_SECONDS = max(0.5, _float_env("SORA_RETRY_BASE_DELAY", "2"))
SORA_RETRY_MAX_DELAY_SECONDS = max(
    SORA_RETRY_BASE_DELAY_SECONDS,
    _float_env("SORA_RETRY_MAX_DELAY", "30"),
)
SORA_RETRY_JITTER_SECONDS = max(0.0, _float_env("SORA_RETRY_JITTER", "0.5"))


KLING_API_BASE_URL = (os.getenv("KLING_API_BASE_URL") or "https://api-beijing.klingai.com").rstrip("/")
KLING_API_KEY = os.getenv("KLING_API_KEY")
KLING_ACCESS_KEY = os.getenv("KLING_ACCESS_KEY")
KLING_SECRET_KEY = os.getenv("KLING_SECRET_KEY")
try:
    _kling_token_ttl = int(os.getenv("KLING_TOKEN_TTL", "1800"))
except ValueError:
    _kling_token_ttl = 1800
KLING_TOKEN_TTL_SECONDS = max(300, _kling_token_ttl)
KLING_DEFAULT_MODEL_NAME = os.getenv("KLING_MODEL_NAME") or "kling-v3"
KLING_DEFAULT_MODE = os.getenv("KLING_MODE", "std")
KLING_POLL_INTERVAL_SECONDS = max(1.0, _float_env("KLING_POLL_INTERVAL", "3"))
KLING_POLL_TIMEOUT_SECONDS = max(60.0, _float_env("KLING_POLL_TIMEOUT", "900"))
KLING_DOWNLOAD_CHUNK_SIZE = max(262144, int(os.getenv("KLING_DOWNLOAD_CHUNK_SIZE", "1048576")))
try:
    _kling_create_max_retries = int(os.getenv("KLING_CREATE_MAX_RETRIES", "5"))
except ValueError:
    _kling_create_max_retries = 5
KLING_CREATE_MAX_RETRIES = max(1, _kling_create_max_retries)
KLING_CREATE_RETRY_BASE_DELAY_SECONDS = max(
    0.5, _float_env("KLING_CREATE_RETRY_BASE_DELAY", "2")
)
KLING_CREATE_RETRY_MAX_DELAY_SECONDS = max(
    KLING_CREATE_RETRY_BASE_DELAY_SECONDS,
    _float_env("KLING_CREATE_RETRY_MAX_DELAY", "30"),
)
KLING_CREATE_RETRY_JITTER_SECONDS = max(0.0, _float_env("KLING_CREATE_RETRY_JITTER", "0.5"))

# Jimeng configuration
JIMENG_ACCESS_KEY_ID = os.getenv("JIMENG_ACCESS_KEY_ID") or os.getenv("JIMENG_ACCESS_KEY")
JIMENG_API_BASE_URL = (os.getenv("JIMENG_API_BASE_URL") or "https://visual.volcengineapi.com").rstrip("/")
JIMENG_POLL_INTERVAL_SECONDS = max(1.0, _float_env("JIMENG_POLL_INTERVAL", "3"))
# Jimeng often needs more than 15 minutes under load; its video_url lasts 1 hour.
JIMENG_POLL_TIMEOUT_SECONDS = max(60.0, _float_env("JIMENG_POLL_TIMEOUT", "1800"))
JIMENG_REGION = os.getenv("JIMENG_REGION", "cn-north-1")
def _int_env(name: str, default: int, minimum: int) -> int:
    try:
        return max(minimum, int(os.getenv(name, str(default))))
    except ValueError:
        return default


# Concurrent tasks each provider allows per account (official limits, 2026-10):
# Sora 2 on Azure runs 2 video jobs at once; Kling allows the active video
# pack's concurrency (20 for the current pack; 10 leaves room for a second
# backend on the same account); Jimeng 3.0 Pro allows 1 on the free tier and 2
# when paid; Seedance allows 3 for individual and 10 for enterprise accounts.
SORA_MAX_CONCURRENT_TASKS = _int_env("SORA_MAX_CONCURRENT_TASKS", 2, 1)
KLING_MAX_CONCURRENT_TASKS = _int_env("KLING_MAX_CONCURRENT_TASKS", 10, 1)
JIMENG_MAX_CONCURRENT_TASKS = _int_env("JIMENG_MAX_CONCURRENT_TASKS", 1, 1)
SEEDANCE_MAX_CONCURRENT_TASKS = _int_env("SEEDANCE_MAX_CONCURRENT_TASKS", 3, 1)
SEEDANCE_CREATE_MAX_RETRIES = _int_env("SEEDANCE_CREATE_MAX_RETRIES", 5, 0)
# Seconds between Sora status checks; the SDK default of 1s is far more than a
# multi-minute render needs.
SORA_POLL_INTERVAL_MS = _int_env("SORA_POLL_INTERVAL_MS", 5000, 1000)
try:
    JIMENG_SUBMIT_MAX_RETRIES = max(0, int(os.getenv("JIMENG_SUBMIT_MAX_RETRIES", "5")))
except ValueError:
    JIMENG_SUBMIT_MAX_RETRIES = 5
JIMENG_SUBMIT_RETRY_BASE_DELAY_SECONDS = max(0.0, _float_env("JIMENG_SUBMIT_RETRY_BASE_DELAY", "5"))
JIMENG_REQ_KEY = "jimeng_ti2v_v30_pro"
JIMENG_SECRET_ACCESS_KEY = os.getenv("JIMENG_SECRET_ACCESS_KEY") or os.getenv("JIMENG_SECRET_KEY")
JIMENG_SECURITY_TOKEN = os.getenv("JIMENG_SECURITY_TOKEN")
JIMENG_SERVICE = os.getenv("JIMENG_SERVICE", "cv")
JIMENG_SUPPORTED_ASPECT_RATIOS = ("16:9", "4:3", "1:1", "3:4", "9:16", "21:9")

# Seedance 2.5 (Volcengine Ark) configuration
def _bool_env(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None or not value.strip():
        return default
    return value.strip().lower() not in ("0", "false", "no", "off")


# Kling 3.0 generates synchronized speech, sound effects, and ambience when on.
KLING_SOUND = _bool_env("KLING_SOUND", True)

ARK_API_KEY = os.getenv("ARK_API_KEY")
SEEDANCE_API_URL = (
    os.getenv("SEEDANCE_API_URL")
    or "https://ark.cn-beijing.volces.com/api/v3/contents/generations/tasks"
).rstrip("/")
SEEDANCE_MODEL = os.getenv("SEEDANCE_MODEL") or "doubao-seedance-2-5-260628"
SEEDANCE_GENERATE_AUDIO = _bool_env("SEEDANCE_GENERATE_AUDIO", True)
SEEDANCE_WATERMARK = _bool_env("SEEDANCE_WATERMARK", False)
# Optional output resolution such as "720p"; omitted from requests when unset.
SEEDANCE_RESOLUTION = (os.getenv("SEEDANCE_RESOLUTION") or "").strip() or None
# Role for the scene's start image: "first_frame" pins the opening frame;
# "reference_image" only conditions the look.
SEEDANCE_IMAGE_ROLE = (os.getenv("SEEDANCE_IMAGE_ROLE") or "first_frame").strip()
SEEDANCE_POLL_INTERVAL_SECONDS = max(2.0, _float_env("SEEDANCE_POLL_INTERVAL", "10"))
SEEDANCE_POLL_TIMEOUT_SECONDS = max(60.0, _float_env("SEEDANCE_POLL_TIMEOUT", "1200"))
SEEDANCE_SUPPORTED_ASPECT_RATIOS = ("16:9", "4:3", "1:1", "3:4", "9:16", "21:9")


# Foundry resource hosting the Fal deployments, e.g.
# https://<resource>.services.ai.azure.com
FOUNDRY_FAL_ENDPOINT = (os.getenv("FOUNDRY_FAL_ENDPOINT") or "").strip().rstrip("/")
# entra (default) signs in with Microsoft Entra ID; key sends FOUNDRY_FAL_API_KEY.
FOUNDRY_FAL_AUTH = (os.getenv("FOUNDRY_FAL_AUTH") or "entra").strip().lower()
FOUNDRY_FAL_API_KEY = os.getenv("FOUNDRY_FAL_API_KEY")
FAL_GENERATE_AUDIO = _bool_env("FAL_GENERATE_AUDIO", True)
# MiniMax H3 requires a prompt expansion mode on every request.
FAL_MINIMAX_PROMPT_EXPANSION = (os.getenv("FAL_MINIMAX_PROMPT_EXPANSION") or "balanced").strip()
# Concurrent renders per Fal deployment. Each deployment accepts 2 submissions
# per minute by default (HTTP 429 beyond that, retried); status checks and
# downloads are not counted.
FAL_MAX_CONCURRENT_TASKS = _int_env("FAL_MAX_CONCURRENT_TASKS", 2, 1)
FAL_CREATE_MAX_RETRIES = _int_env("FAL_CREATE_MAX_RETRIES", 5, 0)
FAL_POLL_INTERVAL_SECONDS = max(2.0, _float_env("FAL_POLL_INTERVAL", "10"))
FAL_POLL_TIMEOUT_SECONDS = max(60.0, _float_env("FAL_POLL_TIMEOUT", "1800"))

# Reference videos for reference-to-video (MiniMax H3 Max). Limits from the
# Foundry docs and the route's request validation (2026-12): at most 3 videos,
# each 2-15 s, 15 s combined.
REFERENCE_VIDEO_MAX_COUNT = 3
REFERENCE_VIDEO_MIN_SECONDS = 2.0
REFERENCE_VIDEO_MAX_SECONDS = 15.0
REFERENCE_VIDEO_MAX_TOTAL_SECONDS = 15.0
REFERENCE_VIDEO_MAX_UPLOAD_BYTES = _int_env("REFERENCE_VIDEO_MAX_UPLOAD_MB", 200, 1) * 1024 * 1024
# Longest side after re-encoding; keeps the clips small enough to send inline.
REFERENCE_VIDEO_MAX_SIDE = _int_env("REFERENCE_VIDEO_MAX_SIDE", 1280, 320)

# Cloudflare R2 public bucket used to host Seedance reference images, since Ark
# only accepts media by URL.
R2_ACCOUNT_ID = os.getenv("R2_ACCOUNT_ID")
R2_BUCKET = os.getenv("R2_BUCKET")
R2_PUBLIC_BASE_URL = (os.getenv("R2_PUBLIC_BASE_URL") or "").rstrip("/")
R2_ACCESS_KEY_ID = os.getenv("R2_ACCESS_KEY_ID")
R2_SECRET_ACCESS_KEY = os.getenv("R2_SECRET_ACCESS_KEY")
R2_JURISDICTION = (os.getenv("R2_JURISDICTION") or "").strip().lower()
R2_UPLOAD_PREFIX = (os.getenv("R2_UPLOAD_PREFIX") or "seedance-refs").strip("/")

# Where job data lives. "local" (default) keeps everything in output/;
# "blob" mirrors output/ to a private Azure Blob container so cloud jobs and
# media survive redeploys (see backend/output_storage.py).
SUPPORTED_OUTPUT_STORAGE = ("local", "blob")
_output_storage_env = (os.getenv("OUTPUT_STORAGE") or "local").strip().lower()
OUTPUT_STORAGE = _output_storage_env if _output_storage_env in SUPPORTED_OUTPUT_STORAGE else "local"
AZURE_STORAGE_ACCOUNT_URL = (os.getenv("AZURE_STORAGE_ACCOUNT_URL") or "").rstrip("/")
OUTPUT_BLOB_CONTAINER = os.getenv("OUTPUT_BLOB_CONTAINER") or "output"
OUTPUT_SYNC_INTERVAL_SECONDS = max(3.0, _float_env("OUTPUT_SYNC_INTERVAL_SECONDS", "15"))

# Azure content understanding configuration
AZURE_CONTENT_UNDERSTANDING_ENDPOINT = (os.getenv("AZURE_CONTENT_UNDERSTANDING_ENDPOINT") or "").rstrip("/")
# 2025-05-01-preview (and its prebuilt-videoAnalyzer) is retired: the service
# answers HTTP 410. prebuilt-videoSearch needs a completion model mapped in the
# resource's Content Understanding defaults (PATCH /contentunderstanding/defaults).
AZURE_CONTENT_UNDERSTANDING_API_VERSION = os.getenv(
    "AZURE_CONTENT_UNDERSTANDING_API_VERSION",
    "2025-11-01",
)
# "entra" (default) signs in with Microsoft Entra ID (az login locally, managed
# identity in Azure) and needs the "Cognitive Services User" role on the
# resource; "key" sends AZURE_CONTENT_UNDERSTANDING_API_KEY, which fails once
# key-based authentication is disabled on the resource.
SUPPORTED_CONTENT_UNDERSTANDING_AUTH_MODES = ("key", "entra")
_content_understanding_auth_env = (os.getenv("AZURE_CONTENT_UNDERSTANDING_AUTH") or "entra").strip().lower()
AZURE_CONTENT_UNDERSTANDING_AUTH = (
    _content_understanding_auth_env
    if _content_understanding_auth_env in SUPPORTED_CONTENT_UNDERSTANDING_AUTH_MODES
    else "entra"
)
AZURE_CONTENT_UNDERSTANDING_API_KEY = os.getenv("AZURE_CONTENT_UNDERSTANDING_API_KEY")
AZURE_CONTENT_UNDERSTANDING_ANALYZER_ID = os.getenv(
    "AZURE_CONTENT_UNDERSTANDING_ANALYZER_ID",
    "prebuilt-videoSearch",
)
CONTENT_UNDERSTANDING_POLL_INTERVAL = max(
    1.0, _float_env("CONTENT_UNDERSTANDING_POLL_INTERVAL", "2")
)
CONTENT_UNDERSTANDING_POLL_TIMEOUT = max(
    60.0, _float_env("CONTENT_UNDERSTANDING_POLL_TIMEOUT", "600")
)
try:
    _max_upload_mb = int(os.getenv("CONTENT_UNDERSTANDING_MAX_UPLOAD_MB", "200"))
except ValueError:
    _max_upload_mb = 200
CONTENT_UNDERSTANDING_MAX_UPLOAD_BYTES = max(1, _max_upload_mb) * 1024 * 1024

try:
    _max_inline_image_mb = int(os.getenv("JSON_IMAGE_MAX_UPLOAD_MB", "20"))
except ValueError:
    _max_inline_image_mb = 20
JSON_IMAGE_MAX_UPLOAD_BYTES = max(1, _max_inline_image_mb) * 1024 * 1024

try:
    _subprocess_timeout = float(os.getenv("SUBPROCESS_TIMEOUT_SECONDS", "1800"))
except (TypeError, ValueError):
    _subprocess_timeout = 1800.0
DEFAULT_SUBPROCESS_TIMEOUT_SECONDS = max(1.0, _subprocess_timeout)

# Azure configuration
# All text/vision reasoning (storyboard refinement, scene splitting, first-frame
# prompts, character extraction, segment descriptions) runs on one deployment.
REASONING_DEPLOYMENT = os.getenv("AZURE_OPENAI_REASONING_DEPLOYMENT") or "gpt-6.1-sol"
SUPPORTED_REASONING_EFFORTS = ("low", "medium", "high", "xhigh")
_reasoning_effort_env = (os.getenv("AZURE_OPENAI_REASONING_EFFORT") or "medium").strip().lower()
REASONING_EFFORT = (
    _reasoning_effort_env if _reasoning_effort_env in SUPPORTED_REASONING_EFFORTS else "medium"
)
try:
    _reasoning_headroom = int(os.getenv("AZURE_OPENAI_REASONING_TOKEN_HEADROOM", "8000"))
except ValueError:
    _reasoning_headroom = 8000
# Reasoning tokens count against max_output_tokens, so each call reserves extra
# budget on top of the visible answer it needs.
REASONING_TOKEN_HEADROOM = max(0, _reasoning_headroom)
# The reasoning deployment may live on a different resource than Sora. A
# separate endpoint needs its own key: the Sora key would only return 401 there.
_reasoning_endpoint = (os.getenv("AZURE_OPENAI_REASONING_ENDPOINT") or "").rstrip("/")
if _reasoning_endpoint:
    AZURE_TEXT_ENDPOINT = _reasoning_endpoint
    AZURE_TEXT_API_KEY = os.getenv("AZURE_OPENAI_REASONING_API_KEY")
else:
    AZURE_TEXT_ENDPOINT = (os.getenv("AZURE_OPENAI_ENDPOINT") or os.getenv("ENDPOINT_URL") or "").rstrip("/")
    AZURE_TEXT_API_KEY = os.getenv("AZURE_OPENAI_API_KEY")
AZURE_TEXT_API_VERSION = os.getenv("AZURE_OPENAI_API_VERSION", "2025-04-01-preview")

# Image generation runs on the Microsoft Foundry GPT Image 2.5 deployment, which
# is served from the OpenAI v1-compatible endpoint (openai.OpenAI, not AzureOpenAI).
FOUNDRY_IMAGE_ENDPOINT = (
    os.getenv("FOUNDRY_GPT_IMAGE_ENDPOINT")
    or "https://testaistudio0307049060.services.ai.azure.com/openai/v1"
).rstrip("/")
FOUNDRY_IMAGE_API_KEY = os.getenv("FOUNDRY_GPT_IMAGE_API_KEY")
AZURE_IMAGE_DEPLOYMENT = os.getenv("FOUNDRY_GPT_IMAGE_DEPLOYMENT") or "gpt-image-2.5-sunburst"
FOUNDRY_IMAGE_TIMEOUT_SECONDS = max(30.0, _float_env("FOUNDRY_GPT_IMAGE_TIMEOUT", "300"))
# How the Sora resource is called: "entra" (default) signs in with Microsoft
# Entra ID (az login locally, managed identity in Azure); "key" sends
# AZURE_OPENAI_API_KEY, which fails once key-based authentication is disabled.
SUPPORTED_AZURE_OPENAI_AUTH_MODES = ("key", "entra")
_azure_openai_auth_env = (os.getenv("AZURE_OPENAI_AUTH") or "entra").strip().lower()
AZURE_OPENAI_AUTH = (
    _azure_openai_auth_env if _azure_openai_auth_env in SUPPORTED_AZURE_OPENAI_AUTH_MODES else "entra"
)
AZURE_OPENAI_ENTRA_SCOPE = "https://cognitiveservices.azure.com/.default"
_TEXT_CLIENT: AzureOpenAI | OpenAI | None = None
_VIDEO_CLIENT: AsyncOpenAI | None = None
_IMAGE_CLIENT: OpenAI | None = None


def _configure_logging() -> logging.Logger:
    level_name = (os.getenv("LOG_LEVEL") or "ERROR").upper()
    level = getattr(logging, level_name, logging.ERROR)
    quiet_uvicorn = (os.getenv("QUIET_UVICORN_LOGS") or "1").strip().lower() not in (
        "0",
        "false",
        "no",
    )
    log_path = OUTPUT_DIR / "video_workflow.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)

    logger = logging.getLogger("video_workflow")
    if logger.handlers:
        return logger
    logger.setLevel(level)
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")

    file_handler = logging.FileHandler(log_path, encoding="utf-8")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    logger.addHandler(stream_handler)

    logger.propagate = False
    if quiet_uvicorn:
        _quiet_uvicorn_logs()
    logger.debug("Logging configured at %s", level_name)
    return logger


logger = _configure_logging()


def azure_text_client() -> AzureOpenAI | OpenAI | None:
    """Create or reuse the shared client for the reasoning deployment.

    Endpoints ending in ``/openai/v1`` (Foundry v1 API) use ``openai.OpenAI``;
    classic Azure OpenAI resource endpoints use ``AzureOpenAI``.
    """

    logger.debug(
        "Azure reasoning config deployment=%s effort=%s endpoint=%s",
        REASONING_DEPLOYMENT,
        REASONING_EFFORT,
        AZURE_TEXT_ENDPOINT,
    )

    if not AZURE_TEXT_ENDPOINT or not AZURE_TEXT_API_KEY:
        logger.debug("Azure OpenAI credentials not configured; skipping prompt refinement client.")
        return None

    global _TEXT_CLIENT  # type: ignore[assignment]
    try:
        client = _TEXT_CLIENT
    except NameError:
        client = None

    if client is None:
        if AZURE_TEXT_ENDPOINT.endswith("/openai/v1"):
            logger.debug("Creating OpenAI v1 client for reasoning deployment")
            client = OpenAI(base_url=AZURE_TEXT_ENDPOINT, api_key=AZURE_TEXT_API_KEY)
        else:
            logger.debug("Creating AzureOpenAI client for reasoning deployment")
            client = AzureOpenAI(
                api_key=AZURE_TEXT_API_KEY,
                azure_endpoint=AZURE_TEXT_ENDPOINT,
                api_version=AZURE_TEXT_API_VERSION,
            )
        _TEXT_CLIENT = client  # type: ignore[assignment]
    else:
        logger.debug("Reusing cached AzureOpenAI client for refinement")
    
    return client


def entra_token_provider() -> Callable[[], Awaitable[str]]:
    """Return an async Entra ID bearer-token provider for Azure OpenAI.

    Uses the sync credential (requests transport) in a worker thread, so no
    async HTTP stack is needed. Tokens are cached and refreshed by azure-identity.
    """

    from azure.identity import DefaultAzureCredential, get_bearer_token_provider

    sync_provider = get_bearer_token_provider(DefaultAzureCredential(), AZURE_OPENAI_ENTRA_SCOPE)

    async def provider() -> str:
        return await asyncio.to_thread(sync_provider)

    return provider


def video_client() -> AsyncOpenAI:
    global _VIDEO_CLIENT  # type: ignore[assignment]
    if _VIDEO_CLIENT is not None:
        return _VIDEO_CLIENT
    endpoint = (os.getenv("ENDPOINT_URL") or os.getenv("AZURE_OPENAI_ENDPOINT") or "").rstrip("/")
    if not endpoint:
        raise RuntimeError("Configure ENDPOINT_URL or AZURE_OPENAI_ENDPOINT before using remix features.")
    if AZURE_OPENAI_AUTH == "entra":
        credential: str | Callable[[], Awaitable[str]] = entra_token_provider()
    else:
        api_key = os.getenv("AZURE_OPENAI_API_KEY") or os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise RuntimeError(
                "Configure AZURE_OPENAI_API_KEY (or set AZURE_OPENAI_AUTH=entra) before using remix features."
            )
        credential = api_key
    _VIDEO_CLIENT = AsyncOpenAI(api_key=credential, base_url=f"{endpoint}/openai/v1/", timeout=900.0)
    return _VIDEO_CLIENT


def reasoning_request_options(max_output_tokens: int) -> dict[str, Any]:
    """Return the shared Responses API kwargs for the reasoning deployment.

    ``max_output_tokens`` is the budget for the visible answer; reasoning
    headroom is added so medium-effort thinking cannot starve the output.
    """

    return {
        "model": REASONING_DEPLOYMENT,
        "reasoning": {"effort": REASONING_EFFORT},
        "max_output_tokens": max_output_tokens + REASONING_TOKEN_HEADROOM,
    }


def azure_image_client() -> OpenAI | None:
    """Create or reuse a shared Foundry GPT Image 2.5 client.

    SDK retries are disabled: a timed-out image request may already have been
    processed, and an automatic retry would be billed twice.
    """

    if not FOUNDRY_IMAGE_API_KEY:
        logger.debug("FOUNDRY_GPT_IMAGE_API_KEY not configured; skipping image client.")
        return None

    global _IMAGE_CLIENT  # type: ignore[assignment]
    if _IMAGE_CLIENT is None:
        _IMAGE_CLIENT = OpenAI(
            base_url=FOUNDRY_IMAGE_ENDPOINT,
            api_key=FOUNDRY_IMAGE_API_KEY,
            timeout=FOUNDRY_IMAGE_TIMEOUT_SECONDS,
            max_retries=0,
        )
    return _IMAGE_CLIENT


def extract_response_text(response: Any) -> str:
    """Normalize Azure Responses API output into plain text."""

    output_text: Optional[str] = getattr(response, "output_text", None)
    if isinstance(output_text, str) and output_text:
        return output_text

    chunks: list[str] = []
    output = getattr(response, "output", None)
    if output:
        for item in output:
            content = getattr(item, "content", None)
            if not content:
                continue
            for piece in content:
                text = getattr(piece, "text", None)
                if isinstance(text, str):
                    chunks.append(text)

    if not chunks:
        data = getattr(response, "data", None)
        if data:
            for datum in data:
                content = getattr(datum, "content", None)
                if not content:
                    continue
                for piece in content:
                    text = getattr(piece, "text", None)
                    if isinstance(text, str):
                        chunks.append(text)

    return "".join(chunks)


def allowed_origins() -> list[str]:
    configured = os.getenv("SORA_WORKFLOW_ALLOWED_ORIGINS")
    if not configured:
        return [
            "http://localhost:3000",
            "http://127.0.0.1:3000",
            "http://localhost:3001",
            "http://127.0.0.1:3001",
            "http://localhost:3002",
            "http://127.0.0.1:3002",
        ]
    values = [origin.strip() for origin in configured.split(",")]
    return [origin for origin in values if origin]


__all__ = [
    "AZURE_CONTENT_UNDERSTANDING_ANALYZER_ID",
    "AZURE_CONTENT_UNDERSTANDING_API_KEY",
    "AZURE_CONTENT_UNDERSTANDING_API_VERSION",
    "AZURE_CONTENT_UNDERSTANDING_AUTH",
    "AZURE_CONTENT_UNDERSTANDING_ENDPOINT",
    "AZURE_IMAGE_DEPLOYMENT",
    "AZURE_OPENAI_AUTH",
    "AZURE_OPENAI_ENTRA_SCOPE",
    "AZURE_TEXT_API_KEY",
    "AZURE_TEXT_API_VERSION",
    "AZURE_TEXT_ENDPOINT",
    "CONTENT_UNDERSTANDING_MAX_UPLOAD_BYTES",
    "JSON_IMAGE_MAX_UPLOAD_BYTES",
    "DEFAULT_SUBPROCESS_TIMEOUT_SECONDS",
    "CONTENT_UNDERSTANDING_POLL_INTERVAL",
    "CONTENT_UNDERSTANDING_POLL_TIMEOUT",
    "DATA_URL_PATTERN",
    "DEFAULT_SORA_RESOLUTION",
    "DEFAULT_IMAGE_GENERATOR",
    "DEFAULT_REPRODUCE_REFERENCE_MODE",
    "DEFAULT_REPRODUCE_SEGMENTATION",
    "DEFAULT_VIDEO_PROVIDER",
    "FINAL_VIDEO_PATH",
    "FOUNDRY_IMAGE_API_KEY",
    "FOUNDRY_IMAGE_ENDPOINT",
    "FOUNDRY_IMAGE_TIMEOUT_SECONDS",
    "HEADER_PATTERN",
    "JIMENG_ACCESS_KEY_ID",
    "JIMENG_ALLOWED_DURATIONS",
    "JIMENG_API_BASE_URL",
    "JIMENG_POLL_INTERVAL_SECONDS",
    "JIMENG_POLL_TIMEOUT_SECONDS",
    "JIMENG_MAX_CONCURRENT_TASKS",
    "KLING_MAX_CONCURRENT_TASKS",
    "SEEDANCE_CREATE_MAX_RETRIES",
    "SEEDANCE_MAX_CONCURRENT_TASKS",
    "SORA_MAX_CONCURRENT_TASKS",
    "SORA_POLL_INTERVAL_MS",
    "JIMENG_REGION",
    "JIMENG_SUBMIT_MAX_RETRIES",
    "JIMENG_SUBMIT_RETRY_BASE_DELAY_SECONDS",
    "JIMENG_REQ_KEY",
    "JIMENG_SECRET_ACCESS_KEY",
    "JIMENG_SECURITY_TOKEN",
    "JIMENG_SERVICE",
    "JIMENG_SUPPORTED_ASPECT_RATIOS",
    "ARK_API_KEY",
    "R2_ACCESS_KEY_ID",
    "R2_ACCOUNT_ID",
    "R2_BUCKET",
    "R2_JURISDICTION",
    "R2_PUBLIC_BASE_URL",
    "R2_SECRET_ACCESS_KEY",
    "R2_UPLOAD_PREFIX",
    "SEEDANCE_ALLOWED_DURATIONS",
    "SEEDANCE_API_URL",
    "SEEDANCE_GENERATE_AUDIO",
    "SEEDANCE_IMAGE_ROLE",
    "SEEDANCE_MODEL",
    "SEEDANCE_POLL_INTERVAL_SECONDS",
    "SEEDANCE_POLL_TIMEOUT_SECONDS",
    "SEEDANCE_RESOLUTION",
    "SEEDANCE_SUPPORTED_ASPECT_RATIOS",
    "SEEDANCE_WATERMARK",
    "REFERENCE_VIDEO_MAX_COUNT",
    "REFERENCE_VIDEO_MAX_SECONDS",
    "REFERENCE_VIDEO_MAX_SIDE",
    "REFERENCE_VIDEO_MAX_TOTAL_SECONDS",
    "REFERENCE_VIDEO_MAX_UPLOAD_BYTES",
    "REFERENCE_VIDEO_MIN_SECONDS",
    "REFERENCE_VIDEO_PROVIDERS",
    "DEFAULT_REPRODUCE_VIDEO_PROVIDER",
    "FALLBACK_VIDEO_PROVIDER",
    "LEGACY_VIDEO_PROVIDER",
    "SUPPORTED_REPRODUCE_VIDEO_PROVIDERS",
    "normalize_reproduce_video_provider",
    "FAL_CREATE_MAX_RETRIES",
    "FAL_GENERATE_AUDIO",
    "FAL_MAX_CONCURRENT_TASKS",
    "FAL_MINIMAX_PROMPT_EXPANSION",
    "FAL_MODELS",
    "FAL_POLL_INTERVAL_SECONDS",
    "FAL_POLL_TIMEOUT_SECONDS",
    "FAL_VIDEO_PROVIDERS",
    "FOUNDRY_FAL_API_KEY",
    "FOUNDRY_FAL_AUTH",
    "FOUNDRY_FAL_ENDPOINT",
    "FalModelSpec",
    "KLING_API_BASE_URL",
    "KLING_API_KEY",
    "KLING_ACCESS_KEY",
    "KLING_SECRET_KEY",
    "KLING_TOKEN_TTL_SECONDS",
    "KLING_DEFAULT_MODE",
    "KLING_DEFAULT_MODEL_NAME",
    "KLING_DOWNLOAD_CHUNK_SIZE",
    "KLING_CREATE_MAX_RETRIES",
    "KLING_CREATE_RETRY_BASE_DELAY_SECONDS",
    "KLING_CREATE_RETRY_MAX_DELAY_SECONDS",
    "KLING_CREATE_RETRY_JITTER_SECONDS",
    "KLING_POLL_INTERVAL_SECONDS",
    "KLING_POLL_TIMEOUT_SECONDS",
    "KLING_SOUND",
    "KLING_ALLOWED_DURATIONS",
    "AZURE_STORAGE_ACCOUNT_URL",
    "OUTPUT_BLOB_CONTAINER",
    "OUTPUT_DIR",
    "OUTPUT_STORAGE",
    "OUTPUT_SYNC_INTERVAL_SECONDS",
    "PROMPTS_DIR",
    "REASONING_DEPLOYMENT",
    "REASONING_EFFORT",
    "REASONING_TOKEN_HEADROOM",
    "SUPPORTED_REASONING_EFFORTS",
    "RESOLUTION_PATTERN",
    "ROOT",
    "REPRODUCE_DEFAULT_THREADS",
    "SUPPORTED_REPRODUCE_REFERENCE_MODES",
    "REPRODUCE_SEGMENT_FRAME_SAMPLES",
    "SCENE_IMAGE_DIR",
    "SCENE_IMAGE_PATTERN",
    "SCENE_IMAGE_RESAMPLE",
    "SCENE_IMAGE_SIZE",
    "SCENE_TAIL_PATTERN",
    "SCENES_DIR",
    "SCRIPT_PATH",
    "SINGLE_VIDEO_DB_PATH",
    "SUPPORTED_VIDEO_PROVIDERS",
    "SUPPORTED_IMAGE_GENERATORS",
    "SUPPORTED_REPRODUCE_SEGMENTERS",
    "SINGLE_VIDEO_JOBS_DIR",
    "VIDEO_INSIGHT_DB_PATH",
    "VIDEO_INSIGHT_JOBS_DIR",
    "SORA_CLIENT",
    "SORA_CLIP_DURATION_SECONDS",
    "SORA_ALLOWED_DURATIONS",
    "SORA_PROMPT_GUIDE_URL",
    "SORA_BLOCK_RETRIES",
    "SORA_TRANSIENT_RETRIES",
    "SORA_RETRY_BASE_DELAY_SECONDS",
    "SORA_RETRY_MAX_DELAY_SECONDS",
    "SORA_RETRY_JITTER_SECONDS",
    "STATIC_URL_PREFIX",
    "TMP_DIR",
    "WORKFLOW_DB_PATH",
    "allowed_origins",
    "azure_image_client",
    "azure_text_client",
    "entra_token_provider",
    "extract_response_text",
    "logger",
    "normalize_image_generator",
    "normalize_video_provider",
    "reasoning_request_options",
    "allowed_durations_for_provider",
    "video_client",
]
