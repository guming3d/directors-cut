import { fireEvent, render, screen } from "@testing-library/react";
import { createRef } from "react";
import { describe, expect, it, vi } from "vitest";
import { Checkbox } from "../Checkbox";

describe("Checkbox", () => {
  it("toggles like a native checkbox", () => {
    const onChange = vi.fn();
    render(<Checkbox aria-label="Select job" checked={false} onChange={onChange} />);

    fireEvent.click(screen.getByRole("checkbox", { name: "Select job" }));

    expect(onChange).toHaveBeenCalledTimes(1);
  });

  it("keeps clicks from reaching a clickable row", () => {
    const onRowClick = vi.fn();
    render(
      <div onClick={onRowClick}>
        <Checkbox aria-label="Select job" checked={false} onChange={() => {}} />
      </div>,
    );

    fireEvent.click(screen.getByRole("checkbox"));

    expect(onRowClick).not.toHaveBeenCalled();
  });

  it("forwards its ref so callers can set the indeterminate state", () => {
    const ref = createRef<HTMLInputElement>();
    render(<Checkbox ref={ref} aria-label="Select all" checked={false} onChange={() => {}} />);

    expect(ref.current?.type).toBe("checkbox");
  });
});
