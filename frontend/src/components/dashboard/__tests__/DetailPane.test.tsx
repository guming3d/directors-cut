import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { DetailHeader } from "../DetailHeader";
import { JobProgress } from "../JobProgress";

const translate = (value: string) => value;

describe("JobProgress", () => {
  it("shows progress while a job runs", () => {
    render(<JobProgress status="running" percent={42} error={null} translate={translate} />);

    expect(screen.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "42");
  });

  it("shows nothing once a job completes", () => {
    const { container } = render(<JobProgress status="completed" percent={100} error={null} translate={translate} />);

    expect(container).toBeEmptyDOMElement();
  });

  it("shows the error, not a progress bar, when a job fails", () => {
    render(<JobProgress status="failed" percent={85} error="rate limit exceeded" translate={translate} />);

    expect([screen.queryByRole("progressbar"), screen.getByText("rate limit exceeded")]).toEqual([
      null,
      expect.anything(),
    ]);
  });
});

describe("DetailHeader", () => {
  const renderHeader = (props?: Partial<Parameters<typeof DetailHeader>[0]>) =>
    render(
      <DetailHeader
        title="清晨海岸"
        status="completed"
        language="en"
        facts={["Kling", "1280x720"]}
        timing={["Started Oct 11, 7:08 PM", "Took 8 min"]}
        {...props}
      />,
    );

  it("spells out the status once", () => {
    renderHeader();

    expect(screen.getAllByText("Completed")).toHaveLength(1);
  });

  it("lists each fact", () => {
    renderHeader();

    expect(screen.getByText("1280x720")).toBeInTheDocument();
  });

  it("puts technical ids in the title tooltip", () => {
    renderHeader({ titleHint: "Video ID: abc" });

    expect(screen.getByRole("heading")).toHaveAttribute("title", "清晨海岸\nVideo ID: abc");
  });

  it("shows the user's note", () => {
    renderHeader({ note: "Client cut" });

    expect(screen.getByText("Client cut")).toBeInTheDocument();
  });
});
