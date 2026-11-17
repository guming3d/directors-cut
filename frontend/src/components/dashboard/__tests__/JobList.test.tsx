import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { JobList, JobListItem } from "../JobList";

const translate = (value: string) => value;

const makeItem = (overrides?: Partial<JobListItem>): JobListItem => ({
  id: "job_123456789012",
  title: "清晨海岸",
  status: "running",
  detail: "Planning scenes",
  progress: 0.42,
  startedAt: "2024-01-01T00:00:00Z",
  facts: [
    { label: "Model", value: "Kling V3 Pro (Foundry)" },
    { label: "Resolution", value: "720x1280" },
  ],
  ...overrides,
});

const renderList = (props?: Partial<Parameters<typeof JobList>[0]>) => {
  const onOpen = vi.fn();
  const onSelect = vi.fn();
  render(
    <JobList
      items={[makeItem()]}
      activeId={null}
      selectedIds={new Set()}
      onSelect={onSelect}
      onOpen={onOpen}
      emptyText="Nothing yet"
      language="en"
      translate={translate}
      testIdPrefix="workflow"
      {...props}
    />,
  );
  return { onOpen, onSelect, row: () => screen.getByTestId("workflow-row-job_123456789012") };
};

describe("JobList", () => {
  it("opens a job when its row is clicked", () => {
    const { onOpen, row } = renderList();

    fireEvent.click(within(row()).getByRole("button"));

    expect(onOpen).toHaveBeenCalledWith("job_123456789012");
  });

  it("shows the status and progress on the title line", () => {
    const { row } = renderList();

    const titleLine = within(row()).getByText("清晨海岸").parentElement as HTMLElement;
    expect([within(titleLine).getByText("In Progress"), within(titleLine).getByText("42%")]).toHaveLength(2);
  });

  it("keeps the stage in the row's tooltip", () => {
    const { row } = renderList();

    expect(within(row()).getByRole("button")).toHaveAttribute("title", "清晨海岸 — Planning scenes");
  });

  it("shows progress inside the table's status cell while running", () => {
    const { row } = renderList({ layout: "table" });

    const status = within(row()).getAllByRole("cell")[4];
    expect(within(status).getByText("42%")).toBeInTheDocument();
  });

  it("selects for deletion without opening the job", () => {
    const { onOpen, onSelect, row } = renderList();

    fireEvent.click(within(row()).getByRole("checkbox"));

    expect([onSelect.mock.calls[0]?.[0], onOpen.mock.calls.length]).toEqual(["job_123456789012", 0]);
  });

  it("marks the open job as current", () => {
    const { row } = renderList({ activeId: "job_123456789012" });

    expect(within(row()).getByRole("button")).toHaveAttribute("aria-current", "true");
  });

  it("shows the empty text when there are no jobs", () => {
    renderList({ items: [] });

    expect(screen.getByText("Nothing yet")).toBeInTheDocument();
  });

  it("hides progress for a completed job", () => {
    const { row } = renderList({ items: [makeItem({ status: "completed", progress: 1 })] });

    expect(within(row()).queryByText("100%")).not.toBeInTheDocument();
  });

  it("keeps progress for a failed job", () => {
    const { row } = renderList({ items: [makeItem({ status: "failed", progress: 0.6 })] });

    expect(within(row()).getByText("60%")).toBeInTheDocument();
  });

  it("opens a job from the full-width table", () => {
    const { onOpen, row } = renderList({ layout: "table" });

    fireEvent.click(row());

    expect(onOpen).toHaveBeenCalledWith("job_123456789012");
  });

  it("selects from the table without opening the job", () => {
    const { onOpen, row } = renderList({ layout: "table" });

    fireEvent.click(within(row()).getByRole("checkbox"));

    expect(onOpen).not.toHaveBeenCalled();
  });

  it("gives each fact its own table column", () => {
    renderList({ layout: "table" });

    expect(screen.getAllByRole("columnheader").map((cell) => cell.textContent)).toEqual([
      "",
      "Title",
      "Model",
      "Resolution",
      "Status",
      "Started",
    ]);
  });

  it("shows each fact in its column", () => {
    const { row } = renderList({ layout: "table" });

    expect(within(row()).getByText("Kling V3 Pro (Foundry)")).toBeInTheDocument();
  });

  it("keeps the full start time in the started cell's tooltip", () => {
    const { row } = renderList({ layout: "table" });

    const started = within(row()).getAllByRole("cell").at(-1) as HTMLElement;
    expect(started).toHaveAttribute("title", new Date("2024-01-01T00:00:00Z").toLocaleString());
  });

  it("selects every job from the header checkbox", () => {
    const onSelect = vi.fn();
    const items = [makeItem({ id: "a" }), makeItem({ id: "b" }), makeItem({ id: "c" })];
    renderList({ layout: "table", items, selectedIds: new Set(["b"]), onSelect });

    fireEvent.click(screen.getByRole("checkbox", { name: "Select all" }));

    expect(onSelect.mock.calls.map((call) => call[0])).toEqual(["a", "c"]);
  });

  it("clears every job from the header checkbox once all are selected", () => {
    const onSelect = vi.fn();
    const items = [makeItem({ id: "a" }), makeItem({ id: "b" })];
    renderList({ layout: "table", items, selectedIds: new Set(["a", "b"]), onSelect });

    fireEvent.click(screen.getByRole("checkbox", { name: "Select all" }));

    expect(onSelect.mock.calls.map((call) => call[0])).toEqual(["a", "b"]);
  });

  it("marks the header checkbox as partly selected", () => {
    const items = [makeItem({ id: "a" }), makeItem({ id: "b" })];
    renderList({ layout: "table", items, selectedIds: new Set(["a"]) });

    expect((screen.getByRole("checkbox", { name: "Select all" }) as HTMLInputElement).indeterminate).toBe(true);
  });
});
