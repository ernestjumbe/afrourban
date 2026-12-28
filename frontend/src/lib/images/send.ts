import { UPLOAD_FAILED_MESSAGE } from './messages';
import type { UploadTarget } from './schemas';

const MAX_SILENCE_MS = 120_000;

/**
 * Send a file from the browser to the address Django gave. `onProgress` gets 0
 * to 100. Every failure rejects with the message to show.
 *
 * `XMLHttpRequest`, because `fetch` does not report how much was sent. Extra
 * headers or cookies would make the storage's CORS check fail.
 */
export function sendImage(file: File, { url, fields }: UploadTarget, onProgress: (percent: number) => void): Promise<void> {
    return new Promise((resolve, reject) => {
        const request = new XMLHttpRequest();
        const body = new FormData();
        let silence: ReturnType<typeof setTimeout>;

        const waitForMore = () => {
            clearTimeout(silence);
            silence = setTimeout(() => request.abort(), MAX_SILENCE_MS);
        };

        Object.entries(fields).forEach(([name, value]) => body.append(name, value));
        // The storage ignores every field after the file.
        body.append('file', file);

        request.upload.addEventListener('progress', (event) => {
            waitForMore();

            if (event.lengthComputable && event.total > 0) {
                onProgress(Math.round((event.loaded / event.total) * 100));
            }
        });
        // Runs once after success, refusal, a network error and `abort()`. The status is 0 for the last two.
        request.addEventListener('loadend', () => {
            clearTimeout(silence);

            if (request.status >= 200 && request.status < 300) {
                resolve();
            } else {
                reject(new Error(UPLOAD_FAILED_MESSAGE));
            }
        });

        request.open('POST', url);
        waitForMore();
        request.send(body);
    });
}
