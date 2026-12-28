import type { FormState } from '@/lib/forms/form-state';

import type { OrganizationFormValues } from './schemas';

/**
 * Form state for the create/edit form. `values` echoes what was submitted so
 * the form keeps the user's input after React resets it following an action.
 */
export type OrganizationFormState = FormState & { values?: OrganizationFormValues };
