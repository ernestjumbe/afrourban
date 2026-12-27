/** `ReportReason` and `ProfileReport.NOTE_MAX_LENGTH` in `backend/apps/members/models.py`. */
export const REPORT_REASONS = [
    { value: 'name', label: 'The name' },
    { value: 'picture', label: 'The picture' },
    { value: 'bio', label: 'The bio' },
    { value: 'other', label: 'Something else' },
] as const;

export type ReportReason = (typeof REPORT_REASONS)[number]['value'];

export const REPORT_NOTE_MAX = 500;
