import type { FormState } from '@/lib/forms/form-state';

import type { OrganizationFormValues } from './schemas';

/** One choice in the town field. */
export type PlaceOption = { id: number; label: string };

/** What the town field gets back for the text typed so far. */
export type PlaceSearchResult = { ok: true; places: PlaceOption[] } | { ok: false };

/**
 * Form state for the create/edit form. `values` echoes what was submitted so
 * the form keeps the user's input after React resets it following an action.
 */
export type OrganizationFormState = FormState & { values?: OrganizationFormValues };
