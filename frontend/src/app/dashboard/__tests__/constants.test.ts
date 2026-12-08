import { describe, expect, it } from "vitest";
import {
  DEFAULT_REPRODUCE_VIDEO_PROVIDER,
  REPRODUCE_VIDEO_PROVIDER_OPTIONS,
  VIDEO_PROVIDER_OPTIONS,
  getDurationOptions,
  isFalProvider,
} from "../constants";
import { activeStageLabel, formatElapsed, formatRelativeTime, formatShortDateTime, workflowTitle } from "../utils";

describe("getDurationOptions", () => {
  it("offers the cheap 4-second option for Seedance", () => {
    expect(getDurationOptions("seedance")).toEqual(["4", "5", "8", "10", "12"]);
  });

  it("keeps Kling and Jimeng on 5 or 10 seconds", () => {
    expect(getDurationOptions("jimeng")).toEqual(["5", "10"]);
  });

  it("falls back to Sora durations for unknown providers", () => {
    expect(getDurationOptions(null)).toEqual(["4", "8", "12"]);
  });
});

describe("VIDEO_PROVIDER_OPTIONS", () => {
  it("includes Seedance", () => {
    expect(VIDEO_PROVIDER_OPTIONS).toContain("seedance");
  });
});

describe("Foundry Fal models", () => {
  it("lists all four Fal deployments as providers", () => {
    expect(VIDEO_PROVIDER_OPTIONS).toEqual(
      expect.arrayContaining([
        "fal-kling-v3-pro",
        "fal-ltx-2.5-pro",
        "fal-minimax-h3-max",
        "fal-minimax-h3-max-turbo",
      ]),
    );
  });

  it("starts Kling V3 Pro at 4 seconds", () => {
    expect(getDurationOptions("fal-kling-v3-pro")[0]).toBe("4");
  });

  it("starts LTX 2.5 Pro at its 6-second minimum", () => {
    expect(getDurationOptions("fal-ltx-2.5-pro")).toEqual(["6", "8", "10"]);
  });

  it("does not treat inherited object keys as Fal providers", () => {
    expect(isFalProvider("constructor")).toBe(false);
  });
});

describe("REPRODUCE_VIDEO_PROVIDER_OPTIONS", () => {
  it("defaults reproduce to Kling V3 Pro on Foundry", () => {
    expect(REPRODUCE_VIDEO_PROVIDER_OPTIONS).toContain(DEFAULT_REPRODUCE_VIDEO_PROVIDER);
  });

  it("offers every Fal model for reproduce", () => {
    expect(REPRODUCE_VIDEO_PROVIDER_OPTIONS.filter((option) => isFalProvider(option))).toHaveLength(4);
  });
});

describe("workflowTitle", () => {
  it("uses the first scene's title", () => {
    expect(workflowTitle("**Scene 1 (清晨海岸)**\nText", "abcdef123456", "Workflow")).toBe("清晨海岸");
  });

  it("falls back to the first line without markdown", () => {
    expect(workflowTitle("# A lighthouse at dusk\nMore", "abcdef123456", "Workflow")).toBe("A lighthouse at dusk");
  });

  it("falls back to the job id when there is no script", () => {
    expect(workflowTitle(null, "abcdef123456", "Workflow")).toBe("Workflow abcdef12");
  });
});

describe("activeStageLabel", () => {
  it("shows the stage while a job runs", () => {
    expect(activeStageLabel("running", "rendering", "en")).toBe("Rendering video clips");
  });

  it("drops the stage once a job has completed", () => {
    expect(activeStageLabel("completed", "completed", "en")).toBeUndefined();
  });

  it("drops the stage once a job has failed", () => {
    expect(activeStageLabel("failed", "rendering", "en")).toBeUndefined();
  });
});

describe("formatRelativeTime", () => {
  const now = Date.parse("2026-11-17T12:00:00Z");

  it("switches to a short date after a week", () => {
    expect(formatRelativeTime("2026-10-12T12:00:00Z", "en", now)).toBe("Oct 12");
  });

  it("shows a Chinese short date after a week", () => {
    expect(formatRelativeTime("2026-10-12T12:00:00Z", "zh", now)).toBe("10月12日");
  });

  it("adds the year for an older year", () => {
    expect(formatRelativeTime("2025-10-12T12:00:00Z", "en", now)).toBe("Oct 12, 2025");
  });

  it("says how many days ago in English", () => {
    expect(formatRelativeTime("2026-11-14T12:00:00Z", "en", now)).toBe("3 days ago");
  });

  it("says how many days ago in Chinese", () => {
    expect(formatRelativeTime("2026-11-14T12:00:00Z", "zh", now)).toBe("3天前");
  });

  it("uses minutes for recent jobs", () => {
    expect(formatRelativeTime("2026-11-17T11:55:00Z", "en", now)).toBe("5 minutes ago");
  });

  it("shows a dash when there is no start time", () => {
    expect(formatRelativeTime(null, "en", now)).toBe("—");
  });
});

describe("formatElapsed", () => {
  it("rounds to minutes", () => {
    expect(formatElapsed("2026-10-11T19:08:09Z", "2026-10-11T19:16:27Z", "en")).toBe("8 min");
  });

  it("uses hours for long jobs", () => {
    expect(formatElapsed("2026-10-11T10:00:00Z", "2026-10-11T11:05:00Z", "en")).toBe("1 h 5 min");
  });

  it("speaks Chinese", () => {
    expect(formatElapsed("2026-10-11T19:08:09Z", "2026-10-11T19:16:27Z", "zh")).toBe("8 分钟");
  });

  it("has nothing to say for a job still running", () => {
    expect(formatElapsed("2026-10-11T19:08:09Z", null, "en")).toBeNull();
  });
});

describe("formatShortDateTime", () => {
  const now = Date.parse("2026-11-17T12:00:00Z");

  it("omits the current year", () => {
    expect(formatShortDateTime("2026-10-11T19:08:00", "en", now)).toBe("Oct 11, 7:08 PM");
  });

  it("adds an older year", () => {
    expect(formatShortDateTime("2025-10-11T19:08:00", "en", now)).toBe("Oct 11, 2025, 7:08 PM");
  });
});
