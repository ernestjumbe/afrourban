import { act, cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const mocks = vi.hoisted(() => ({ startImageUpload: vi.fn(), sendImage: vi.fn() }));
vi.mock('@/lib/images/actions', () => ({ startImageUpload: mocks.startImageUpload }));
vi.mock('@/lib/images/send', () => ({ sendImage: mocks.sendImage }));

import { ImageUploadField, type ImageUploadResult } from '@/components/account';

const target = { url: 'https://bucket.test/', fields: { key: 'k' } };
const MB = 1024 * 1024;
const PENDING_MESSAGE = 'Your image is still being prepared. Press Upload to check again.';

function makeFile(name = 'avatar.png', type = 'image/png', size = 1024) {
    // Only says that it is that large: real megabytes make the tests slow.
    return Object.defineProperty(new File(['x'], name, { type }), 'size', { value: size });
}

afterEach(() => {
    cleanup();
});

/** A promise the test settles when it wants to. */
function later<T>() {
    let resolve!: (value: T) => void;
    const promise = new Promise<T>((done) => (resolve = done));

    return { promise, resolve };
}

const chooser = () => screen.getByLabelText(/(choose|replace) image/i);
const uploadButton = () => screen.getByRole('button', { name: /upload|saving/i });

function renderField(uploadAction: (uploadId: string) => Promise<ImageUploadResult>) {
    render(<ImageUploadField label="Avatar" kind="avatar" currentUrl={null} shape="circle" uploadAction={uploadAction} />);
}

describe('ImageUploadField', () => {
    const createObjectURL = vi.fn(() => 'blob:preview-1');
    const revokeObjectURL = vi.fn();

    beforeEach(() => {
        Object.defineProperty(URL, 'createObjectURL', { configurable: true, writable: true, value: createObjectURL });
        Object.defineProperty(URL, 'revokeObjectURL', { configurable: true, writable: true, value: revokeObjectURL });
        mocks.startImageUpload.mockReset().mockResolvedValue({ ok: true, id: 'id-1', target });
        mocks.sendImage.mockReset().mockResolvedValue(undefined);
    });

    afterEach(() => {
        vi.clearAllMocks();
        vi.restoreAllMocks();
    });

    it('says which files it takes before one is chosen', () => {
        renderField(vi.fn());

        expect(screen.getByText('JPEG, PNG or WebP, up to 10 MB.')).toBeVisible();
        expect(chooser()).toHaveAccessibleDescription('JPEG, PNG or WebP, up to 10 MB.');
        expect(chooser()).toHaveAttribute('accept', 'image/jpeg,image/png,image/webp');
    });

    it.each([
        ['a text file', makeFile('notes.txt', 'text/plain'), 'Use a JPEG, PNG or WebP image.'],
        ['one byte over 10 MB', makeFile('big.png', 'image/png', 10 * MB + 1), 'Images must be 10 MB or smaller.'],
    ])('refuses %s at once and sends nothing', async (_name, file, message) => {
        const user = userEvent.setup({ applyAccept: false });
        renderField(vi.fn());

        await user.upload(chooser(), file);

        expect(chooser()).toHaveAccessibleDescription(`JPEG, PNG or WebP, up to 10 MB. ${message}`);
        expect(chooser()).toHaveAttribute('aria-invalid', 'true');
        expect(uploadButton()).toBeDisabled();
        expect(createObjectURL).not.toHaveBeenCalled();
        expect(mocks.startImageUpload).not.toHaveBeenCalled();
    });

    it('sends the file to the storage, shows each step, then attaches the upload', async () => {
        const user = userEvent.setup();
        const [sent, saved] = [later<void>(), later<ImageUploadResult>()];
        const uploadAction = vi.fn(() => saved.promise);
        const file = makeFile('avatar.png', 'image/png', 10 * MB);
        mocks.sendImage.mockReturnValue(sent.promise);
        renderField(uploadAction);

        await user.upload(chooser(), file);
        expect(createObjectURL).toHaveBeenCalledWith(file);
        expect(screen.getByRole('img', { name: 'Preview of new avatar' })).toHaveAttribute('src', 'blob:preview-1');

        const status = screen.getByRole('status');
        expect(status).toBeEmptyDOMElement();
        await user.click(uploadButton());

        await waitFor(() => expect(mocks.sendImage).toHaveBeenCalledOnce());
        expect(mocks.startImageUpload).toHaveBeenCalledExactlyOnceWith('avatar', 'image/png', 10 * MB);
        expect(mocks.sendImage.mock.calls[0]![0]).toBe(file);
        expect(mocks.sendImage.mock.calls[0]![1]).toEqual(target);

        act(() => mocks.sendImage.mock.calls[0]![2](40));
        expect(status).toHaveTextContent('Uploading… 40%');
        // Shown, but not read out for every percent.
        expect(screen.getByText('40%')).toHaveAttribute('aria-hidden', 'true');
        expect(uploadAction).not.toHaveBeenCalled();

        await act(async () => sent.resolve());
        expect(status).toHaveTextContent('Preparing image…');
        expect(uploadAction).toHaveBeenCalledExactlyOnceWith('id-1');

        await act(async () => saved.resolve({ status: 'success', message: 'Avatar updated.' }));
        expect(await screen.findByText('Avatar updated.')).toBeInTheDocument();
        expect(status).toBeEmptyDOMElement();
        expect(revokeObjectURL).toHaveBeenCalledWith('blob:preview-1');
        expect(uploadButton()).toBeDisabled();
    });

    it.each([
        ['the start is refused', () => mocks.startImageUpload.mockResolvedValueOnce({ ok: false, message: 'You have uploaded many images. Try again later.' }), 'You have uploaded many images. Try again later.'],
        ['the file does not arrive', () => mocks.sendImage.mockRejectedValueOnce(new Error('x')), 'The upload did not finish. Try again.'],
        ['our server cannot be reached', () => mocks.startImageUpload.mockRejectedValueOnce(new TypeError('Failed to fetch')), 'The upload did not finish. Try again.'],
    ])('keeps the file when %s, so that Upload can be pressed again', async (_name, fail, message) => {
        const user = userEvent.setup();
        const uploadAction = vi.fn(async () => ({ status: 'success' as const, message: 'Avatar updated.' }));
        fail();
        renderField(uploadAction);

        await user.upload(chooser(), makeFile());
        await user.click(uploadButton());

        expect(await screen.findByRole('alert')).toHaveTextContent(message);
        expect(uploadAction).not.toHaveBeenCalled();
        expect(screen.getByRole('img', { name: 'Preview of new avatar' })).toBeInTheDocument();

        await user.click(uploadButton());
        expect(await screen.findByText('Avatar updated.')).toBeInTheDocument();
        expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    });

    it('checks again without sending when the image is still being prepared', async () => {
        const user = userEvent.setup();
        const uploadAction = vi
            .fn<(uploadId: string) => Promise<ImageUploadResult>>()
            .mockResolvedValueOnce({ status: 'error', pending: true, message: PENDING_MESSAGE })
            .mockResolvedValueOnce({ status: 'success', message: 'Avatar updated.' });
        renderField(uploadAction);

        await user.upload(chooser(), makeFile());
        await user.click(uploadButton());
        expect(await screen.findByRole('alert')).toHaveTextContent(PENDING_MESSAGE);

        await user.click(uploadButton());
        expect(await screen.findByText('Avatar updated.')).toBeInTheDocument();
        expect(uploadAction.mock.calls).toEqual([['id-1'], ['id-1']]);
        expect(mocks.sendImage).toHaveBeenCalledOnce();
    });

    it('forgets the upload when it failed or when another file is chosen', async () => {
        const user = userEvent.setup();
        const uploadAction = vi
            .fn<(uploadId: string) => Promise<ImageUploadResult>>()
            .mockResolvedValueOnce({ status: 'error', message: 'We could not read this image. Try another one.' })
            .mockResolvedValueOnce({ status: 'error', pending: true, message: PENDING_MESSAGE })
            .mockResolvedValueOnce({ status: 'success', message: 'Avatar updated.' });
        ['id-1', 'id-2', 'id-3'].forEach((id) => mocks.startImageUpload.mockResolvedValueOnce({ ok: true, id, target }));
        renderField(uploadAction);

        await user.upload(chooser(), makeFile());
        await user.click(uploadButton());
        expect(await screen.findByText('We could not read this image. Try another one.')).toBeInTheDocument();

        await user.click(uploadButton());
        expect(await screen.findByText(PENDING_MESSAGE)).toBeInTheDocument();

        await user.upload(chooser(), makeFile('other.png'));
        await user.click(uploadButton());
        expect(await screen.findByText('Avatar updated.')).toBeInTheDocument();
        expect(uploadAction.mock.calls).toEqual([['id-1'], ['id-2'], ['id-3']]);
    });

    it('asks for confirmation before removing and only then calls removeAction', async () => {
        const user = userEvent.setup();
        const removeAction = vi.fn(async () => ({ status: 'success' as const, message: 'Cover removed.' }));
        const confirm = vi.spyOn(window, 'confirm').mockReturnValueOnce(false).mockReturnValueOnce(true);

        render(
            <ImageUploadField
                label="Cover"
                kind="event_cover"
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
        expect(await screen.findByText('Cover removed.')).toBeInTheDocument();
    });

    it('hides Remove without a current image or removeAction', () => {
        const { rerender } = render(
            <ImageUploadField label="Logo" kind="organization_logo" currentUrl={null} shape="square" uploadAction={vi.fn()} removeAction={vi.fn()} />,
        );
        expect(screen.queryByRole('button', { name: 'Remove' })).not.toBeInTheDocument();

        rerender(<ImageUploadField label="Logo" kind="organization_logo" currentUrl="https://media.example.test/logo.png" shape="square" uploadAction={vi.fn()} />);
        expect(screen.queryByRole('button', { name: 'Remove' })).not.toBeInTheDocument();
    });

    it('revokes the preview URL on unmount', async () => {
        const user = userEvent.setup();
        const { unmount } = render(<ImageUploadField label="Avatar" kind="avatar" currentUrl={null} shape="circle" uploadAction={vi.fn()} />);

        await user.upload(screen.getByLabelText(/choose image/i), makeFile());
        act(() => unmount());

        expect(revokeObjectURL).toHaveBeenCalledWith('blob:preview-1');
    });
});
