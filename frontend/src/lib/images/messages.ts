import { IMAGE_SIZE_MESSAGE, IMAGE_TYPE_MESSAGE } from '@/lib/forms/image-file';

/* What people read when an upload does not work. Client and server safe. */

export const UPLOAD_FAILED_MESSAGE = 'The upload did not finish. Try again.';
export const STILL_PREPARING_MESSAGE = 'Your image is still being prepared. Press Upload to check again.';
export const TOO_MANY_UPLOADS_MESSAGE = 'You have uploaded many images. Try again later.';

const FAILURE_MESSAGES: Record<string, string> = {
    too_large: IMAGE_SIZE_MESSAGE,
    wrong_type: IMAGE_TYPE_MESSAGE,
    too_many_pixels: 'This image has too many pixels. Use a smaller version.',
    unreadable: 'We could not read this image. Try another one.',
};

/** The message for Django's `failure_code`. */
export function failureMessage(code: string): string {
    return FAILURE_MESSAGES[code] ?? UPLOAD_FAILED_MESSAGE;
}
