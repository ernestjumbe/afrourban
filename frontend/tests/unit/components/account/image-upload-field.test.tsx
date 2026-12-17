import { act, cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { ImageUploadField } from '@/components/account';

function makeFile(name = 'avatar.png', type = 'image/png', size = 1024) {
    return new File([new Uint8Array(size)], name, { type });
}

afterEach(() => {
    cleanup();
});

describe('ImageUploadField', () => {
    const createObjectURL = vi.fn(() => 'blob:preview-1');
    const revokeObjectURL = vi.fn();

    beforeEach(() => {
        Object.defineProperty(URL, 'createObjectURL', { configurable: true, writable: true, value: createObjectURL });
        Object.defineProperty(URL, 'revokeObjectURL', { configurable: true, writable: true, value: revokeObjectURL });
    });

    afterEach(() => {
        vi.clearAllMocks();
        vi.restoreAllMocks();
    });

    it('rejects an invalid file client-side without calling uploadAction', async () => {
        const user = userEvent.setup({ applyAccept: false });
        const uploadAction = vi.fn();
        const validate = vi.fn(() => 'Choose a JPEG, PNG, or WebP image.');

        render(<ImageUploadField label="Avatar" name="avatar" currentUrl={null} shape="circle" uploadAction={uploadAction} validate={validate} />);

        await user.upload(screen.getByLabelText(/choose image/i), makeFile('notes.txt', 'text/plain'));

        expect(validate).toHaveBeenCalledTimes(1);
        expect(screen.getByText('Choose a JPEG, PNG, or WebP image.')).toBeInTheDocument();
        expect(screen.getByLabelText(/choose image/i)).toHaveAttribute('aria-invalid', 'true');
        expect(screen.getByRole('button', { name: 'Upload' })).toBeDisabled();
        expect(createObjectURL).not.toHaveBeenCalled();
        expect(uploadAction).not.toHaveBeenCalled();
    });

    it('rejects files over maxBytes', async () => {
        const user = userEvent.setup();
        const uploadAction = vi.fn();

        render(<ImageUploadField label="Logo" name="logo" currentUrl={null} shape="square" uploadAction={uploadAction} maxBytes={512} />);

        await user.upload(screen.getByLabelText(/choose image/i), makeFile('logo.png', 'image/png', 2048));

        expect(screen.getByText(/or less/)).toBeInTheDocument();
        expect(uploadAction).not.toHaveBeenCalled();
    });

    it('previews the chosen file and uploads it under the field name', async () => {
        const user = userEvent.setup();
        const uploadAction = vi.fn(async (formData: FormData) => {
            void formData;
            return { status: 'success' as const, message: 'Avatar updated.' };
        });
        const file = makeFile();

        render(<ImageUploadField label="Avatar" name="avatar" currentUrl={null} shape="circle" uploadAction={uploadAction} />);

        await user.upload(screen.getByLabelText(/choose image/i), file);

        expect(createObjectURL).toHaveBeenCalledWith(file);
        expect(screen.getByRole('img', { name: 'Preview of new avatar' })).toHaveAttribute('src', 'blob:preview-1');

        await user.click(screen.getByRole('button', { name: 'Upload' }));

        await waitFor(() => expect(uploadAction).toHaveBeenCalledTimes(1));
        const sent = uploadAction.mock.calls[0][0];
        expect(sent).toBeInstanceOf(FormData);
        expect(sent.get('avatar')).toBe(file);
        expect(await screen.findByRole('status')).toHaveTextContent('Avatar updated.');
        expect(revokeObjectURL).toHaveBeenCalledWith('blob:preview-1');
    });

    it('shows server field errors for the field', async () => {
        const user = userEvent.setup();
        const uploadAction = vi.fn(async () => ({
            status: 'error' as const,
            message: 'Upload failed.',
            fieldErrors: { avatar: ['Image is too large.'] },
        }));

        render(<ImageUploadField label="Avatar" name="avatar" currentUrl={null} shape="circle" uploadAction={uploadAction} />);

        await user.upload(screen.getByLabelText(/choose image/i), makeFile());
        await user.click(screen.getByRole('button', { name: 'Upload' }));

        expect(await screen.findByRole('alert')).toHaveTextContent('Upload failed.');
        expect(screen.getByText('Image is too large.')).toBeInTheDocument();
    });

    it('asks for confirmation before removing and only then calls removeAction', async () => {
        const user = userEvent.setup();
        const removeAction = vi.fn(async () => ({ status: 'success' as const, message: 'Cover removed.' }));
        const confirm = vi.spyOn(window, 'confirm').mockReturnValueOnce(false).mockReturnValueOnce(true);

        render(
            <ImageUploadField
                label="Cover"
                name="cover"
                currentUrl="https://media.example.test/cover.jpg"
                shape="banner"
                uploadAction={vi.fn()}
                removeAction={removeAction}
            />,
        );

        expect(screen.getByRole('img', { name: 'Current cover' })).toHaveAttribute('src', 'https://media.example.test/cover.jpg');

        await user.click(screen.getByRole('button', { name: 'Remove' }));
        expect(confirm).toHaveBeenCalledTimes(1);
        expect(removeAction).not.toHaveBeenCalled();

        await user.click(screen.getByRole('button', { name: 'Remove' }));
        expect(confirm).toHaveBeenCalledTimes(2);
        await waitFor(() => expect(removeAction).toHaveBeenCalledTimes(1));
        expect(await screen.findByRole('status')).toHaveTextContent('Cover removed.');
    });

    it('hides Remove without a current image or removeAction', () => {
        const { rerender } = render(
            <ImageUploadField label="Logo" name="logo" currentUrl={null} shape="square" uploadAction={vi.fn()} removeAction={vi.fn()} />,
        );
        expect(screen.queryByRole('button', { name: 'Remove' })).not.toBeInTheDocument();

        rerender(<ImageUploadField label="Logo" name="logo" currentUrl="https://media.example.test/logo.png" shape="square" uploadAction={vi.fn()} />);
        expect(screen.queryByRole('button', { name: 'Remove' })).not.toBeInTheDocument();
    });

    it('revokes the preview URL on unmount', async () => {
        const user = userEvent.setup();
        const { unmount } = render(<ImageUploadField label="Avatar" name="avatar" currentUrl={null} shape="circle" uploadAction={vi.fn()} />);

        await user.upload(screen.getByLabelText(/choose image/i), makeFile());
        act(() => unmount());

        expect(revokeObjectURL).toHaveBeenCalledWith('blob:preview-1');
    });
});
