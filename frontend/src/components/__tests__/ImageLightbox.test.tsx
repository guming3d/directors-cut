import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ImageLightbox } from "../ImageLightbox";

const translate = (value: string) => value;
const images = [
  { src: "/static/character.png", label: "Character references 1" },
  { src: "/static/first.png", label: "First frame" },
];

const renderLightbox = (index: number | null, extra?: { onClose?: () => void; onIndexChange?: (i: number) => void }) =>
  render(
    <ImageLightbox
      images={images}
      index={index}
      onClose={extra?.onClose ?? vi.fn()}
      onIndexChange={extra?.onIndexChange ?? vi.fn()}
      translate={translate}
    />,
  );

describe("ImageLightbox", () => {
  it("shows the clicked image full size", () => {
    renderLightbox(1);

    expect(screen.getByRole("img", { name: "First frame" })).toHaveAttribute("src", "/static/first.png");
  });

  it("stays closed without an index", () => {
    renderLightbox(null);

    expect(screen.queryByRole("img")).toBeNull();
  });

  it("steps to the next image", () => {
    const onIndexChange = vi.fn();
    renderLightbox(0, { onIndexChange });

    fireEvent.click(screen.getByRole("button", { name: "Next image" }));

    expect(onIndexChange).toHaveBeenCalledWith(1);
  });

  it("wraps from the first image back to the last", () => {
    const onIndexChange = vi.fn();
    renderLightbox(0, { onIndexChange });

    fireEvent.keyDown(window, { key: "ArrowLeft" });

    expect(onIndexChange).toHaveBeenCalledWith(1);
  });

  it("has no arrows for a single image", () => {
    render(
      <ImageLightbox images={[images[0]]} index={0} onClose={vi.fn()} onIndexChange={vi.fn()} translate={translate} />,
    );

    expect(screen.queryByRole("button", { name: "Next image" })).toBeNull();
  });

  it("keeps a link to the original file", () => {
    renderLightbox(0);

    expect(screen.getByRole("link", { name: "Open original" })).toHaveAttribute("href", "/static/character.png");
  });
});
