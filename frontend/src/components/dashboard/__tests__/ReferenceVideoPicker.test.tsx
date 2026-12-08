import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ReferenceVideo, ReferenceVideoPicker, totalSeconds } from "../ReferenceVideoPicker";

const translate = (value: string) => value;
const clip = (id: string, seconds: number): ReferenceVideo => ({
  id,
  filename: `${id}.mp4`,
  duration_seconds: seconds,
  url: null,
});

const renderPicker = (props?: Partial<Parameters<typeof ReferenceVideoPicker>[0]>) => {
  const onAdd = vi.fn();
  const onRemove = vi.fn();
  render(
    <ReferenceVideoPicker
      videos={[]}
      uploading={0}
      error={null}
      maxCount={3}
      maxTotalSeconds={15}
      onAdd={onAdd}
      onRemove={onRemove}
      resolveUrl={() => null}
      translate={translate}
      {...props}
    />,
  );
  return { onAdd, onRemove };
};

describe("ReferenceVideoPicker", () => {
  it("adds up the clip lengths", () => {
    expect(totalSeconds([clip("a", 4.5), clip("b", 5)])).toBe(9.5);
  });

  it("shows the clip count and combined length", () => {
    renderPicker({ videos: [clip("a", 4.5), clip("b", 5)] });

    expect(screen.getByText(/2 \/ 3 clips/)).toHaveTextContent("9.5 / 15 s");
  });

  it("warns when the clips run over 15 seconds together", () => {
    renderPicker({ videos: [clip("a", 8), clip("b", 8)] });

    expect(screen.getByRole("alert")).toHaveTextContent("run over 15 s");
  });

  it("removes a clip", () => {
    const { onRemove } = renderPicker({ videos: [clip("a", 4)] });

    fireEvent.click(screen.getByRole("button", { name: "Remove a.mp4" }));

    expect(onRemove).toHaveBeenCalledWith("a");
  });

  it("stops adding once three clips are in", () => {
    renderPicker({ videos: [clip("a", 3), clip("b", 3), clip("c", 3)] });

    expect(screen.getByRole("button", { name: "Add reference videos" })).toBeDisabled();
  });

  it("counts uploads in flight toward the limit", () => {
    renderPicker({ videos: [clip("a", 3)], uploading: 2 });

    expect(screen.getByRole("button", { name: "Add reference videos" })).toBeDisabled();
  });

  it("hands picked files to the uploader", () => {
    const { onAdd } = renderPicker();
    const file = new File(["clip"], "walk.mp4", { type: "video/mp4" });

    fireEvent.change(screen.getByLabelText("Add reference videos", { selector: "input" }), {
      target: { files: [file] },
    });

    expect(onAdd).toHaveBeenCalledWith([file]);
  });

  it("shows an upload error", () => {
    renderPicker({ error: "walk.mp4 is 1.0s; reference videos must be at least 2s." });

    expect(screen.getByRole("alert")).toHaveTextContent("at least 2s");
  });
});
