'use client';

import { ImageUp, Loader2 } from 'lucide-react';
import { unstable_rethrow } from 'next/navigation';
import { type ChangeEvent, useEffect, useId, useRef, useState, useTransition } from 'react';

import { IMAGE_ACCEPT, IMAGE_HINT, validateImageFile } from '@/lib/forms/image-file';
import { startImageUpload } from '@/lib/images/actions';
import { UPLOAD_FAILED_MESSAGE } from '@/lib/images/messages';
import type { ImageKind } from '@/lib/images/schemas';
import { sendImage } from '@/lib/images/send';

import { FieldError } from './field-error';
import { FormMessage, type FormMessageStatus } from './form-message';
import { buttonClassName } from './styles';

export type ImageUploadResult = {
    status: FormMessageStatus;
    message?: string;
    /** The image arrived but is not ready yet: Upload checks again without sending it again. */
    pending?: boolean;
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
    /** What the image is for. It decides the stored sizes. */
    kind: ImageKind;
    currentUrl: string | null;
    /** circle = avatar, square = logo, banner = wide cover. */
    shape: ImageUploadShape;
    /** Attaches the upload with this ID. A Server Action. */
    uploadAction: (uploadId: string) => Promise<ImageUploadResult>;
    removeAction?: () => Promise<ImageRemoveResult>;
};

const frameClassNames: Record<ImageUploadShape, string> = {
    circle: 'h-28 w-28 portrait--circle',
    square: 'h-28 w-28',
    banner: 'aspect-[16/5] w-full',
};

/** Preparing starts when the whole file has been sent. */
type Step = { name: 'uploading'; percent: number } | { name: 'preparing' };

/**
 * Image picker with local preview, a check before uploading, upload with
 * progress, and removal.
 *
 * `'use client'` boundary: owns file selection, object-URL previews, and
 * `window.confirm`. The file goes from the browser straight to the storage. Our
 * server and Django only say where to, and then attach it by its upload ID.
 * Plain `<img>` is used because media is served by the external Django host.
 */
export function ImageUploadField({
    label,
    hidesLabel = false,
    kind,
    currentUrl,
    shape,
    uploadAction,
    removeAction,
}: ImageUploadFieldProps) {
    const inputId = useId();
    const hintId = `${inputId}-hint`;
    const errorId = `${inputId}-error`;
    const inputRef = useRef<HTMLInputElement>(null);

    const [file, setFile] = useState<File | null>(null);
    const [previewUrl, setPreviewUrl] = useState<string | null>(null);
    /** An upload that arrived and is still being prepared. */
    const [pendingUploadId, setPendingUploadId] = useState<string | null>(null);
    const [step, setStep] = useState<Step | null>(null);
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
        setPendingUploadId(null);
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

        const error = validateImageFile(selected);

        if (error) {
            setClientError(error);
            resetSelection();
            return;
        }

        setPendingUploadId(null);
        setFile(selected);
        setPreviewUrl(URL.createObjectURL(selected));
    }

    /** Send the file, unless it is already there, and attach it. */
    async function upload(selected: File): Promise<ImageUploadResult> {
        let uploadId = pendingUploadId;

        if (!uploadId) {
            const started = await startImageUpload(kind, selected.type, selected.size);

            if (!started.ok) {
                return { status: 'error', message: started.message };
            }

            await sendImage(selected, started.target, (percent) => setStep({ name: 'uploading', percent }));
            uploadId = started.id;
        }

        setStep({ name: 'preparing' });

        const response = await uploadAction(uploadId);
        setPendingUploadId(response.pending ? uploadId : null);

        return response;
    }

    function handleUpload() {
        if (!file) {
            return;
        }

        setResult({ status: 'idle' });
        setStep(pendingUploadId ? { name: 'preparing' } : { name: 'uploading', percent: 0 });

        startTransition(async () => {
            try {
                const response = await upload(file);
                setResult(response);

                // After a failure the file stays, so that Upload can be pressed again.
                if (response.status === 'success') {
                    resetSelection();
                }
            } catch (error) {
                // An expired login answers with a redirect, which Next.js throws.
                unstable_rethrow(error);
                setPendingUploadId(null);
                setResult({ status: 'error', message: UPLOAD_FAILED_MESSAGE });
            } finally {
                setStep(null);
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
    const describedBy = clientError ? `${hintId} ${errorId}` : hintId;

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
                            accept={IMAGE_ACCEPT}
                            className="peer sr-only"
                            aria-describedby={describedBy}
                            aria-invalid={clientError !== null}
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

                    {/* Always there, or screen readers miss the first change. The percentage is only shown: it would be read out all the time. */}
                    <div role="status" className="text-[17px] empty:hidden">
                        {step?.name === 'uploading' ? (
                            <>
                                Uploading… <span aria-hidden="true">{step.percent}%</span>
                                <span aria-hidden="true" className="upload-progress block">
                                    <span style={{ width: `${step.percent}%` }} />
                                </span>
                            </>
                        ) : step ? (
                            'Preparing image…'
                        ) : null}
                    </div>
                    <p id={hintId} className="registration-field__hint">
                        {IMAGE_HINT}
                    </p>
                    <FieldError id={errorId} messages={clientError ? [clientError] : []} />
                </div>
            </div>
        </fieldset>
    );
}
