# Password reset routes

Lets a member who cannot log in set a new password with an emailed link.

- `/password-reset`: [page](../page.tsx), [form](../_components/RequestResetForm.tsx), [action](../actions.ts).
- `/password-reset/confirm?token=…`: [page](../confirm/page.tsx), [form](../confirm/_components/ConfirmResetForm.tsx), [action](../confirm/actions.ts).
- [ResetField](../_components/ResetField.tsx): the labelled input both forms use.

See [implementation](implementation.md), and [users](../../../../../backend/apps/users/docs/architecture.md) for the Django side.
