import type { Ticket } from '@/lib/api/client';

export const user = { id: 'u1', email: 'mara@example.com', name: 'Mara Lind', locale: 'en' as const };
export const firm = { id: 'o1', name: 'Nordlicht Laden', role: 'technician' as const };

export const ticket: Ticket = {
  id: 't1',
  number: 7,
  title: 'Cable is torn',
  description: 'At the left socket.',
  kind: 'repair',
  priority: 'urgent',
  state: 'open',
  site_id: 's1',
  site: 'Hafen West',
  station_id: 'c1',
  station: 'Einfahrt',
  due_on: null,
  assigned_to: 'u1',
  assignee: 'Mara Lind',
  created_at: '2026-12-20T08:00:00Z',
  changed_at: '2026-12-20T08:00:00Z',
  done_at: null,
  alarm: null,
  checklists: [
    {
      id: 'l1',
      name: 'After a repair',
      steps: [
        { id: 'p1', text: 'Housing undamaged', answer: 'check', unit: null, required: true, value: null, answered_at: null, answered_by: null },
        { id: 'p2', text: 'Insulation resistance', answer: 'number', unit: 'MΩ', required: true, value: null, answered_at: null, answered_by: null },
      ],
    },
  ],
  photos: [],
  parts: [],
  entries: [{ id: 'e1', at: '2026-12-20T08:00:00Z', by: 'Jonas Weber', note: null, changes: {} }],
};
