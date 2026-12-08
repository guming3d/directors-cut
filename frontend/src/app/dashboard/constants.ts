import {
  DurationOption,
  ImageGeneratorOption,
  Language,
  ReferenceFrameMode,
  ReproduceSegmentationOption,
  TabId,
  VisualStyle,
} from "@/types/dashboard";
import {
  ArrowPathIcon,
  CheckCircleIcon,
  ClockIcon,
  DocumentTextIcon,
  ExclamationTriangleIcon,
  FilmIcon,
  PlayCircleIcon,
} from "@heroicons/react/24/outline";

export const STATUS_TOKENS: Record<string, { label: string; className: string }> = {
  queued: {
    label: "Queued",
    className: "text-zinc-600 dark:text-slate-300",
  },
  running: {
    label: "In Progress",
    className: "text-zinc-600 dark:text-slate-300",
  },
  completed: {
    label: "Completed",
    className: "text-emerald-600 dark:text-emerald-400",
  },
  failed: {
    label: "Failed",
    className: "text-rose-600 dark:text-rose-400",
  },
};

export const stageIcons: Record<string, typeof DocumentTextIcon> = {
  queued: ClockIcon,
  initializing: ArrowPathIcon,
  planning: DocumentTextIcon,
  rendering: FilmIcon,
  composing: PlayCircleIcon,
  running: ArrowPathIcon,
  completed: CheckCircleIcon,
  failed: ExclamationTriangleIcon,
};

export const terminalStatuses = new Set(["completed", "failed"]);

export const TABS: { id: TabId; label: string }[] = [
  { id: "combined", label: "Storyboard workspace" },
  { id: "single", label: "Single clip console" },
  { id: "insight", label: "Video insight" },
  { id: "reproduce", label: "Video reproduce" },
];

export const LANGUAGE_OPTIONS: Language[] = ["en", "zh"];

export const SORA_DURATION_OPTIONS = ["4", "8", "12"] as const;
export const KLING_DURATION_OPTIONS = ["5", "10"] as const;
export const SEEDANCE_DURATION_OPTIONS = ["4", "5", "8", "10", "12"] as const;
export const resolutionOptions = ["720x1280", "1280x720", "1920x1080"] as const;
// Fal models deployed in Microsoft Foundry; durations mirror FAL_MODELS in backend/config.py.
export const FAL_DURATION_OPTIONS: Record<string, readonly DurationOption[]> = {
  "fal-kling-v3-pro": ["4", "5", "8", "10"],
  "fal-ltx-2.5-pro": ["6", "8", "10"],
  "fal-minimax-h3-max": ["4", "6", "8", "10"],
  "fal-minimax-h3-max-turbo": ["4", "6", "8", "10"],
};
export const VIDEO_PROVIDER_OPTIONS = [
  "sora2",
  "kling",
  "jimeng",
  "seedance",
  "fal-kling-v3-pro",
  "fal-ltx-2.5-pro",
  "fal-minimax-h3-max",
  "fal-minimax-h3-max-turbo",
] as const;

// Reproduce renders each segment from its start (and end) frame: native Kling or a Fal model.
export const REPRODUCE_VIDEO_PROVIDER_OPTIONS = [
  "kling",
  "fal-kling-v3-pro",
  "fal-ltx-2.5-pro",
  "fal-minimax-h3-max",
  "fal-minimax-h3-max-turbo",
] as const;

// Used until the backend reports its reproduce default (Kling V3 Pro on Foundry).
export const DEFAULT_REPRODUCE_VIDEO_PROVIDER = "fal-kling-v3-pro";

// Models that take reference videos (reference-to-video), and their limits; mirror backend/config.py.
export const REFERENCE_VIDEO_PROVIDERS: readonly string[] = ["fal-minimax-h3-max"];
export const REFERENCE_VIDEO_MAX_COUNT = 3;
export const REFERENCE_VIDEO_MAX_TOTAL_SECONDS = 15;

export const isFalProvider = (provider: string | null): provider is string =>
  provider !== null && Object.prototype.hasOwnProperty.call(FAL_DURATION_OPTIONS, provider);

const VIDEO_PROVIDER_LABELS: Record<string, string> = {
  sora2: "Sora 2",
  kling: "Kling",
  jimeng: "Jimeng",
  seedance: "Seedance 2.5",
  "fal-kling-v3-pro": "Kling V3 Pro (Foundry)",
  "fal-ltx-2.5-pro": "LTX 2.5 Pro (Foundry)",
  "fal-minimax-h3-max": "MiniMax H3 Max (Foundry)",
  "fal-minimax-h3-max-turbo": "MiniMax H3 Max Turbo (Foundry)",
};

export const getVideoProviderLabel = (provider: string): string =>
  VIDEO_PROVIDER_LABELS[provider] ?? provider;

export const IMAGE_GENERATOR_OPTIONS: { value: ImageGeneratorOption; label: string }[] = [
  { value: "gpt-image-2.5", label: "Foundry gpt-image-2.5" },
  { value: "kling", label: "Kling image generation" },
  { value: "original", label: "Use original frames (no stylization)" },
];

export const SEGMENTATION_OPTIONS: { value: ReproduceSegmentationOption; label: string }[] = [
  { value: "content_understanding", label: "Azure Content Understanding" },
  { value: "opencv", label: "OpenCV (PySceneDetect)" },
];

export const VISUAL_STYLE_OPTIONS: { value: VisualStyle; label: string }[] = [
  { value: "3d_animation", label: "3D Animation" },
  { value: "2d_animation", label: "2D Animation" },
  { value: "realistic", label: "Realistic" },
];

export const REFERENCE_FRAME_OPTIONS: { value: ReferenceFrameMode; label: string }[] = [
  { value: "start_end", label: "Start + end frames" },
  { value: "start_only", label: "Start frame only" },
];

export const getDurationOptions = (provider: string | null): readonly DurationOption[] => {
  if (isFalProvider(provider)) return FAL_DURATION_OPTIONS[provider];
  if (provider === "seedance") return SEEDANCE_DURATION_OPTIONS;
  if (provider === "kling" || provider === "jimeng") return KLING_DURATION_OPTIONS;
  return SORA_DURATION_OPTIONS;
};

export const getImageGeneratorLabel = (value: string): string => {
  const option = IMAGE_GENERATOR_OPTIONS.find((item) => item.value === value);
  return option ? option.label : value;
};

export const getSegmentationLabel = (value: string): string => {
  const option = SEGMENTATION_OPTIONS.find((item) => item.value === value);
  return option ? option.label : value;
};

export const getReferenceModeLabel = (value: string): string => {
  const option = REFERENCE_FRAME_OPTIONS.find((item) => item.value === value);
  return option ? option.label : value;
};

export const AUTH_STORAGE_KEY = "sora2-authenticated";
export const AUTH_HEADER_STORAGE_KEY = "sora2-auth-header";
export const DEFAULT_WORKFLOW_PROMPT_TEMPLATE = [
  "**Scene 1 (Scene 1 title)**",
  "Scene 1 kling prompt content",
  "",
  "**Scene 2 (Scene 2 title)**",
  "Scene 2 kling prompt content",
  "",
  "**Scene 3 (Scene 3 title) **",
  "Scene 3 kling prompt content",
].join("\n");
