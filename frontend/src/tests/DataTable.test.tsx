import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { DataTable, type Column } from "@/components/ui/DataTable";

interface Row {
  id: number;
  domain: string;
  ms: number;
}

describe("DataTable", () => {
  const columns: Column<Row>[] = [
    {
      key: "domain",
      header: "Domain",
      sortable: true,
      sortValue: (r) => r.domain,
      render: (r) => r.domain,
    },
    {
      key: "ms",
      header: "Latency",
      sortable: true,
      sortValue: (r) => r.ms,
      render: (r) => `${r.ms}ms`,
    },
  ];

  it("sorts rows and triggers row click", () => {
    const onRowClick = vi.fn();
    const rows: Row[] = [
      { id: 1, domain: "z.example.com", ms: 20 },
      { id: 2, domain: "a.example.com", ms: 5 },
    ];
    render(
      <DataTable
        columns={columns}
        rows={rows}
        rowKey={(r) => r.id}
        onRowClick={onRowClick}
      />,
    );

    fireEvent.click(screen.getByText("Domain"));
    const cells = screen.getAllByRole("cell");
    expect(cells[0]).toHaveTextContent("a.example.com");

    fireEvent.click(screen.getByText("a.example.com"));
    expect(onRowClick).toHaveBeenCalledWith(rows[1]);
  });
});
