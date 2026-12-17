import React, { useEffect, useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  DndContext,
  PointerSensor,
  useDraggable,
  useDroppable,
  useSensor,
  useSensors,
  type DragEndEvent,
} from '@dnd-kit/core';
import {
  flexRender,
  getCoreRowModel,
  getPaginationRowModel,
  getSortedRowModel,
  useReactTable,
  type ColumnDef,
  type SortingState,
} from '@tanstack/react-table';
import { Download, Kanban, Map as MapIcon, Search, Table as TableIcon } from 'lucide-react';
import { toast } from 'sonner';
import { api } from '../../api';
import { CivicMap } from '../../components/ui/CivicMap';
import {
  Card,
  PriorityBadge,
  SLABadge,
  StatusBadge,
  formatDateTime,
} from '../../components/ui/Primitives';
import { useAuth } from '../../context/AuthContext';
import type { ComplaintDetail } from '../../types';
import { CaseDetailDrawer } from './CaseDetailDrawer';

const KANBAN_COLUMNS: ComplaintDetail['kanban_stage'][] = [
  'Newly Assigned',
  'In Progress',
  'Awaiting Information',
  'Resolution Submitted',
  'Resolved',
];

const KanbanCard: React.FC<{
  item: ComplaintDetail;
  onOpen: () => void;
  onKeyboardMove: (stage: string) => void;
}> = ({ item, onOpen, onKeyboardMove }) => {
  const { attributes, listeners, setNodeRef, transform, isDragging } = useDraggable({
    id: item.complaint_id,
  });
  const style = transform
    ? { transform: `translate3d(${transform.x}px, ${transform.y}px, 0)` }
    : undefined;

  return (
    <div
      ref={setNodeRef}
      style={style}
      className={`rounded-xl border border-[var(--cf-border)] bg-[var(--cf-surface)] p-3 space-y-2 shadow-xs ${
        isDragging ? 'opacity-70 ring-2 ring-[var(--cf-blue)]' : ''
      }`}
    >
      <div className="flex items-center justify-between gap-2">
        <button
          type="button"
          onClick={onOpen}
          className="text-xs font-bold mono-num text-[var(--cf-blue)] hover:underline cursor-pointer"
        >
          {item.complaint_id}
        </button>
        <div {...listeners} {...attributes} className="cursor-grab text-[10px] px-1.5 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-[var(--cf-text-muted)]">
          Drag
        </div>
      </div>
      <p onClick={onOpen} className="text-xs line-clamp-2 cursor-pointer">
        {item.complaint_text}
      </p>
      <div className="flex flex-wrap items-center gap-1.5">
        <PriorityBadge priority={item.priority} />
        {item.sla_summary && <SLABadge badge={item.sla_summary.sla_badge} />}
      </div>
      <div className="flex items-center justify-between text-[11px] text-[var(--cf-text-muted)] pt-1 border-t border-[var(--cf-border)]">
        <span className="truncate">{item.assigned_department ?? 'Unassigned'}</span>
        <select
          aria-label={`Move ${item.complaint_id} stage`}
          value={item.kanban_stage}
          onChange={(e) => onKeyboardMove(e.target.value)}
          className="rounded border border-[var(--cf-border)] bg-[var(--cf-bg)] px-1 py-0.5 text-[10px]"
        >
          {KANBAN_COLUMNS.map((col) => (
            <option key={col} value={col}>{col}</option>
          ))}
        </select>
      </div>
    </div>
  );
};

const KanbanDropCol: React.FC<{
  stage: string;
  items: ComplaintDetail[];
  onOpenItem: (c: ComplaintDetail) => void;
  onMoveStage: (id: string, stage: string) => void;
}> = ({ stage, items, onOpenItem, onMoveStage }) => {
  const { setNodeRef, isOver } = useDroppable({ id: stage });
  return (
    <div
      ref={setNodeRef}
      className={`rounded-xl border p-3 space-y-2.5 min-h-[420px] ${
        isOver
          ? 'border-[var(--cf-blue)] bg-blue-50/40 dark:bg-blue-950/30'
          : 'border-[var(--cf-border)] bg-[var(--cf-surface-subtle)]'
      }`}
    >
      <div className="flex items-center justify-between text-xs font-semibold pb-1">
        <span>{stage}</span>
        <span className="px-2 py-0.5 rounded-full bg-[var(--cf-surface)] border border-[var(--cf-border)] mono-num">
          {items.length}
        </span>
      </div>
      <div className="space-y-2.5">
        {items.slice(0, 25).map((item) => (
          <KanbanCard
            key={item.complaint_id}
            item={item}
            onOpen={() => onOpenItem(item)}
            onKeyboardMove={(st) => onMoveStage(item.complaint_id, st)}
          />
        ))}
      </div>
    </div>
  );
};

export const DepartmentWorkspacePage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const { systemInfo } = useAuth();
  const [view, setView] = useState<'table' | 'kanban' | 'map'>('table');
  const [complaints, setComplaints] = useState<ComplaintDetail[]>([]);
  const [deptFilter, setDeptFilter] = useState(searchParams.get('department') || '');
  const [statusFilter, setStatusFilter] = useState(searchParams.get('status') || '');
  const [priorityFilter, setPriorityFilter] = useState('');
  const [search, setSearch] = useState(searchParams.get('search') || '');
  const [sorting, setSorting] = useState<SortingState>([]);
  const [selectedIds, setSelectedIds] = useState<Record<string, boolean>>({});
  const [bulkDept, setBulkDept] = useState('');
  const [activeComplaint, setActiveComplaint] = useState<ComplaintDetail | null>(null);

  const sensors = useSensors(useSensor(PointerSensor, { activationConstraint: { distance: 6 } }));

  const load = async () => {
    try {
      const data = await api.listComplaints({
        department: deptFilter || undefined,
        status: statusFilter || undefined,
        priority: priorityFilter || undefined,
        search: search || undefined,
      });
      setComplaints(data);
    } catch {
      setComplaints([]);
    }
  };

  useEffect(() => {
    load();
  }, [deptFilter, statusFilter, priorityFilter, search]);

  const handleMoveStage = async (complaintId: string, stage: string) => {
    let reason = '';
    if (stage === 'Resolved') {
      const input = window.prompt('Enter a brief resolution summary to mark this case Resolved:');
      if (!input || !input.trim()) return;
      reason = input.trim();
    }
    try {
      await api.moveKanban(complaintId, stage, reason);
      toast.success(`${complaintId} moved to ${stage}`);
      load();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Transition blocked.');
    }
  };

  const handleDragEnd = (event: DragEndEvent) => {
    const { active, over } = event;
    if (!over) return;
    const id = String(active.id);
    const targetStage = String(over.id);
    const current = complaints.find((c) => c.complaint_id === id);
    if (current && current.kanban_stage !== targetStage) {
      handleMoveStage(id, targetStage);
    }
  };

  const columns = useMemo<ColumnDef<ComplaintDetail>[]>(
    () => [
      {
        id: 'select',
        header: () => <span>Sel</span>,
        cell: ({ row }) => (
          <input
            type="checkbox"
            checked={Boolean(selectedIds[row.original.complaint_id])}
            onChange={(e) =>
              setSelectedIds((prev) => ({ ...prev, [row.original.complaint_id]: e.target.checked }))
            }
          />
        ),
      },
      {
        accessorKey: 'complaint_id',
        header: 'Reference',
        cell: ({ row }) => (
          <button
            type="button"
            onClick={() => setActiveComplaint(row.original)}
            className="font-bold mono-num text-[var(--cf-blue)] hover:underline cursor-pointer"
          >
            {row.original.complaint_id}
          </button>
        ),
      },
      {
        accessorKey: 'complaint_text',
        header: 'Summary',
        cell: ({ row }) => <span className="line-clamp-1 max-w-xs">{row.original.complaint_text}</span>,
      },
      {
        accessorKey: 'assigned_department',
        header: 'Department',
        cell: ({ row }) => row.original.assigned_department ?? 'Manual Review',
      },
      {
        accessorKey: 'priority',
        header: 'Priority',
        cell: ({ row }) => <PriorityBadge priority={row.original.priority} />,
      },
      {
        accessorKey: 'status',
        header: 'Status',
        cell: ({ row }) => <StatusBadge status={row.original.status} />,
      },
      {
        accessorKey: 'sla_deadline',
        header: 'SLA',
        cell: ({ row }) =>
          row.original.sla_summary ? (
            <SLABadge badge={row.original.sla_summary.sla_badge} />
          ) : (
            formatDateTime(row.original.sla_deadline)
          ),
      },
      {
        accessorKey: 'created_at',
        header: 'Submitted',
        cell: ({ row }) => <span className="mono-num">{formatDateTime(row.original.created_at)}</span>,
      },
    ],
    [selectedIds]
  );

  const table = useReactTable({
    data: complaints,
    columns,
    state: { sorting },
    onSortingChange: setSorting,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
    getPaginationRowModel: getPaginationRowModel(),
    initialState: { pagination: { pageSize: 15 } },
  });

  const checkedIds = Object.keys(selectedIds).filter((k) => selectedIds[k]);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight">Department Workspace</h1>
          <p className="text-xs text-[var(--cf-text-muted)]">
            Switch between Table, Drag-and-Drop Kanban Board, and Mumbai Map views.
          </p>
        </div>
        <div className="flex items-center gap-1 rounded-xl border border-[var(--cf-border)] bg-[var(--cf-surface)] p-1 text-xs">
          {[
            { k: 'table', label: 'Table', icon: <TableIcon className="w-3.5 h-3.5" /> },
            { k: 'kanban', label: 'Kanban', icon: <Kanban className="w-3.5 h-3.5" /> },
            { k: 'map', label: 'Map', icon: <MapIcon className="w-3.5 h-3.5" /> },
          ].map((v) => (
            <button
              key={v.k}
              type="button"
              onClick={() => setView(v.k as typeof view)}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg font-medium cursor-pointer ${
                view === v.k ? 'bg-[var(--cf-blue)] text-white' : 'text-[var(--cf-text-muted)]'
              }`}
            >
              {v.icon}
              {v.label}
            </button>
          ))}
        </div>
      </div>

      {/* Filters & Bulk Actions */}
      <Card className="p-3.5 flex flex-wrap gap-2.5 items-center">
        <div className="flex-1 min-w-[180px] flex items-center gap-2 rounded-lg border border-[var(--cf-border)] bg-[var(--cf-bg)] px-2.5 py-1.5">
          <Search className="w-3.5 h-3.5 text-[var(--cf-text-muted)]" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filter by ID or text..."
            className="w-full bg-transparent text-xs focus:outline-none"
          />
        </div>
        <select
          value={deptFilter}
          onChange={(e) => setDeptFilter(e.target.value)}
          className="rounded-lg border border-[var(--cf-border)] bg-[var(--cf-surface)] px-2.5 py-1.5 text-xs"
        >
          <option value="">All Departments</option>
          {(systemInfo?.departments ?? []).map((d) => (
            <option key={d} value={d}>{d}</option>
          ))}
        </select>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-lg border border-[var(--cf-border)] bg-[var(--cf-surface)] px-2.5 py-1.5 text-xs"
        >
          <option value="">All Statuses</option>
          {['Received', 'Routed', 'In Progress', 'Resolved'].map((s) => (
            <option key={s} value={s}>{s}</option>
          ))}
        </select>
        <select
          value={priorityFilter}
          onChange={(e) => setPriorityFilter(e.target.value)}
          className="rounded-lg border border-[var(--cf-border)] bg-[var(--cf-surface)] px-2.5 py-1.5 text-xs"
        >
          <option value="">All Priorities</option>
          {['Critical', 'High', 'Medium', 'Low'].map((p) => (
            <option key={p} value={p}>{p}</option>
          ))}
        </select>

        {checkedIds.length > 0 && (
          <div className="flex items-center gap-1.5 pl-2 border-l border-[var(--cf-border)]">
            <select
              value={bulkDept}
              onChange={(e) => setBulkDept(e.target.value)}
              className="rounded border border-[var(--cf-border)] bg-[var(--cf-surface)] px-2 py-1 text-xs"
            >
              <option value="">Bulk assign dept...</option>
              {(systemInfo?.departments ?? []).map((d) => (
                <option key={d} value={d}>{d}</option>
              ))}
            </select>
            <button
              type="button"
              onClick={async () => {
                if (!bulkDept) return;
                await api.bulkAssign({ complaint_ids: checkedIds, department_name: bulkDept });
                toast.success(`Assigned ${checkedIds.length} complaints to ${bulkDept}`);
                setSelectedIds({});
                load();
              }}
              className="px-2.5 py-1 rounded bg-[var(--cf-teal)] text-white text-xs font-semibold cursor-pointer"
            >
              Apply ({checkedIds.length})
            </button>
          </div>
        )}

        <button
          type="button"
          onClick={() => {
            const rows = [
              ['Reference', 'Department', 'Priority', 'Status', 'Created'],
              ...complaints.map((c) => [c.complaint_id, c.assigned_department ?? 'Manual', c.priority, c.status, c.created_at]),
            ];
            const blob = new Blob([rows.map((r) => r.join(',')).join('\n')], { type: 'text/csv' });
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = 'civicflow_complaints.csv';
            a.click();
            URL.revokeObjectURL(url);
          }}
          className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-[var(--cf-border)] text-xs cursor-pointer"
        >
          <Download className="w-3.5 h-3.5" /> CSV
        </button>
      </Card>

      {view === 'table' && (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="bg-[var(--cf-surface-subtle)] border-b border-[var(--cf-border)] sticky top-0">
                {table.getHeaderGroups().map((hg) => (
                  <tr key={hg.id}>
                    {hg.headers.map((header) => (
                      <th
                        key={header.id}
                        onClick={header.column.getToggleSortingHandler()}
                        className="px-3.5 py-2.5 font-semibold text-[var(--cf-text-muted)] cursor-pointer select-none"
                      >
                        {flexRender(header.column.columnDef.header, header.getContext())}
                      </th>
                    ))}
                  </tr>
                ))}
              </thead>
              <tbody className="divide-y divide-[var(--cf-border)]">
                {table.getRowModel().rows.map((row) => (
                  <tr key={row.id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                    {row.getVisibleCells().map((cell) => (
                      <td key={cell.id} className="px-3.5 py-2.5">
                        {flexRender(cell.column.columnDef.cell, cell.getContext())}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="px-4 py-2.5 border-t border-[var(--cf-border)] flex items-center justify-between text-xs">
            <span className="text-[var(--cf-text-muted)] mono-num">
              Page {table.getState().pagination.pageIndex + 1} of {Math.max(1, table.getPageCount())} ({complaints.length} records)
            </span>
            <div className="flex gap-2">
              <button
                type="button"
                disabled={!table.getCanPreviousPage()}
                onClick={() => table.previousPage()}
                className="px-2.5 py-1 rounded border border-[var(--cf-border)] disabled:opacity-40 cursor-pointer"
              >
                Prev
              </button>
              <button
                type="button"
                disabled={!table.getCanNextPage()}
                onClick={() => table.nextPage()}
                className="px-2.5 py-1 rounded border border-[var(--cf-border)] disabled:opacity-40 cursor-pointer"
              >
                Next
              </button>
            </div>
          </div>
        </Card>
      )}

      {view === 'kanban' && (
        <DndContext sensors={sensors} onDragEnd={handleDragEnd}>
          <div className="grid grid-cols-1 md:grid-cols-3 xl:grid-cols-5 gap-3.5">
            {KANBAN_COLUMNS.map((stage) => (
              <KanbanDropCol
                key={stage}
                stage={stage}
                items={complaints.filter((c) => c.kanban_stage === stage)}
                onOpenItem={setActiveComplaint}
                onMoveStage={handleMoveStage}
              />
            ))}
          </div>
        </DndContext>
      )}

      {view === 'map' && (
        <CivicMap
          markers={complaints
            .filter((c) => c.latitude != null && c.longitude != null)
            .map((c) => ({
              complaint_id: c.complaint_id,
              lat: c.latitude!,
              lon: c.longitude!,
              department: c.assigned_department ?? 'Manual Review',
              priority: c.priority,
              status: c.status,
              summary: c.complaint_text,
            }))}
          onSelectMarker={(id) => {
            const match = complaints.find((c) => c.complaint_id === id);
            if (match) setActiveComplaint(match);
          }}
          heightClass="h-[500px]"
        />
      )}

      <CaseDetailDrawer
        complaint={activeComplaint}
        onClose={() => setActiveComplaint(null)}
        onUpdated={(updated) => {
          setActiveComplaint(updated);
          load();
        }}
      />
    </div>
  );
};
