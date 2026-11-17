import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { VideoStill } from "../SceneMedia";

describe("VideoStill", () => {
  const still = () =>
    render(<VideoStill src="/static/scene_01.mp4" initialRatio={16 / 9} fit="height" sizeClass="h-20" />).container.querySelector(
      "video",
    ) as HTMLVideoElement;

  it("asks for an early frame so the thumbnail is not black", () => {
    expect(still().getAttribute("src")).toBe("/static/scene_01.mp4#t=0.1");
  });

  it("loads only metadata, not the whole clip", () => {
    expect(still().getAttribute("preload")).toBe("metadata");
  });

  it("stays out of the tab order and screen readers", () => {
    const video = still();
    expect([video.tabIndex, video.getAttribute("aria-hidden"), video.hasAttribute("controls")]).toEqual([-1, "true", false]);
  });
});
