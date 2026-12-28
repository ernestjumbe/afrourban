'use client';

import { ImageUp, Loader2 } from 'lucide-react';
import { type ChangeEvent, useEffect, useId, useRef, useState, useTransition } from 'react';

import { validateImageFile } from '@/lib/forms/image-file';

import { FieldError } from './field-error';
import { FormMessage, type FormMessageStatus } from './form-message';
import { buttonClassName } from './styles';

export type ImageUploadResult = {
    status: FormMessageStatus;
    message?: string;
    fieldErrors?: Record<string, string[]>;
};

export type ImageRemoveResult = {
    status: FormMessageStatus;
    message?: string;
};

export type ImageUploadShape = 'circle' | 'square' | 'banner';

export type ImageUploadFieldProps = {
    label: string;
    /** Show the label to screen readers only, when the heading above says the same. */
    hidesLabel?: boolean;
    /** FormData key the selected file is sent under. */
    name: string;
    currentUrl: string | null;
    /** circle = avatar, square = logo, banner = wide cover. */
    shape: ImageUploadShape;
    uploadAction: (formData: FormData) => Promise<ImageUploadResult>;
    removeAction?: () => Promise<ImageRemoveResult>;
    accept?: string;
    maxBytes?: number;
    /**
     * Client-side check run before uploading. Defaults to the shared JPEG/PNG/WebP, 5 MB rule.
     * Server Components cannot pass functions to this client component, so leave it unset there.
     */
    validate?: (file: File) => string | null;
};

const frameClassNames: Record<ImageUploadShape, string> = {
    circle: 'h-28 w-28 portrait--circle',
    square: 'h-28 w-28',
    banner: 'aspect-[16/5] w-full',
};

function formatBytes(bytes: number): string {
    if (bytes >= 1024 * 1024) {
        return `${Math.round((bytes / (1024 * 1024)) * 10) / 10} MB`;
    }

    return `${Math.round(bytes / 1024)} KB`;
}

/**
 * Image picker with local preview, client-side validation, upload, and removal.
 *
 * `'use client'` boundary: owns file selection, object-URL previews, and
 * `window.confirm`. Uploads go through the supplied Server Action, never
 * directly to Django. Plain `<img>` is used because media is served by the
 * external Django host.
 */
export function ImageUploadField({
    label,
    hidesLabel = false,
    name,
    currentUrl,
    shape,
    uploadAction,
    removeAction,
    accept = 'image/jpeg,image/png,image/webp',
    maxBytes,
    validate = validateImageFile,
}: ImageUploadFieldProps) {
    const inputId = useId();
    const hintId = `${inputId}-hint`;
    const errorId = `${inputId}-error`;
    const inputRef = useRef<HTMLInputElement>(null);

    const [file, setFile] = useState<File | null>(null);
    const [previewUrl, setPreviewUrl] = useState<string | null>(null);
    const [clientError, setClientError] = useState<string | null>(null);
    const [result, setResult] = useState<ImageUploadResult>({ status: 'idle' });
    const [isPending, startTransition] = useTransition();

    // Revoke the previous preview whenever it changes, and on unmount.
    useEffect(() => {
        return () => {
            if (previewUrl) {
                URL.revokeObjectURL(previewUrl);
            }
        };
    }, [previewUrl]);

    function resetSelection() {
        setFile(null);
        setPreviewUrl(null);

        if (inputRef.current) {
            inputRef.current.value = '';
        }
    }

    function handleChange(event: ChangeEvent<HTMLInputElement>) {
        const selected = event.target.files?.[0] ?? null;

        setResult({ status: 'idle' });
        setClientError(null);

        if (!selected) {
            resetSelection();
            return;
        }

        const error =
            maxBytes !== undefined && selected.size > maxBytes
                ? `Choose an image of ${formatBytes(maxBytes)} or less.`
                : validate(selected);

        if (error) {
            setClientError(error);
            resetSelection();
            return;
        }

        setFile(selected);
        setPreviewUrl(URL.createObjectURL(selected));
    }

    function handleUpload() {
        if (!file) {
            return;
        }

        const formData = new FormData();
        formData.append(name, file);

        startTransition(async () => {
            const response = await uploadAction(formData);
            setResult(response);

            if (response.status === 'success') {
                resetSelection();
            }
        });
    }

    function handleRemove() {
        if (!removeAction || !window.confirm(`Remove the current ${label.toLowerCase()}? This cannot be undone.`)) {
            return;
        }

        startTransition(async () => {
            setResult(await removeAction());
        });
    }

    const displayUrl = previewUrl ?? currentUrl;
    const errorMessages = [...(clientError ? [clientError] : []), ...(result.fieldErrors?.[name] ?? [])];
    const describedBy = errorMessages.length > 0 ? `${hintId} ${errorId}` : hintId;
    const formats = accept
        .split(',')
        .map((type) => type.trim().replace(/^image\//, '').replace(/^\./, '').toUpperCase().replace('WEBP', 'WebP'))
        .filter(Boolean)
        .join(', ');
    const hint = `${formats}${maxBytes !== undefined ? `, up to ${formatBytes(maxBytes)}` : ''}.`;

    return (
        <fieldset className="m-0 min-w-0 space-y-4 border-0 p-0" aria-busy={isPending}>
            <legend className={hidesLabel ? 'sr-only' : 'registration-field__label mb-3 p-0'}>{label}</legend>

            <FormMessage status={result.status} message={result.message} />

            <div className={shape === 'banner' ? 'space-y-4' : 'flex flex-col gap-5 sm:flex-row sm:items-center'}>
                <div
                    className={`portrait ${frameClassNames[shape]}`}
                >
                    {displayUrl ? (
                        // eslint-disable-next-line @next/next/no-img-element -- previews are object URLs and media is served by the external Django host
                        <img
                            src={displayUrl}
                            alt={previewUrl ? `Preview of new ${label.toLowerCase()}` : `Current ${label.toLowerCase()}`}
                        />
                    ) : (
                        <ImageUp aria-hidden="true" className="h-7 w-7" />
                    )}
                </div>

                <div className="min-w-0 space-y-3">
                    <div className="flex flex-wrap items-center gap-3">
                        <input
                            ref={inputRef}
                            id={inputId}
                            type="file"
                            accept={accept}
                            className="peer sr-only"
                            aria-describedby={describedBy}
                            aria-invalid={errorMessages.length > 0}
                            disabled={isPending}
                            onChange={handleChange}
                        />
                        <label
                            htmlFor={inputId}
                            className={`${buttonClassName('secondary')} peer-focus-visible:outline-3 peer-focus-visible:outline-offset-3 peer-focus-visible:outline-ink peer-disabled:cursor-not-allowed peer-disabled:opacity-50`}
                        >
                            {displayUrl ? 'Replace image' : 'Choose image'}
                            <span className="sr-only"> for {label.toLowerCase()}</span>
                        </label>

                        <button
                            type="button"
                            onClick={handleUpload}
                            disabled={!file || isPending}
                            aria-busy={isPending}
                            className={buttonClassName('primary')}
                        >
                            {isPending ? <Loader2 aria-hidden="true" className="h-5 w-5 animate-spin" /> : null}
                            {isPending ? 'Saving…' : 'Upload'}
                        </button>

                        {currentUrl && removeAction ? (
                            <button
                                type="button"
                                onClick={handleRemove}
                                disabled={isPending}
                                className={buttonClassName('danger')}
                            >
                                Remove
                            </button>
                        ) : null}
                    </div>

                    <p id={hintId} className="registration-field__hint">
                        {hint}
                    </p>
                    <FieldError id={errorId} messages={errorMessages} />
                </div>
            </div>
        </fieldset>
    );
}
