'use client';

import { useState } from 'react';

/** Copies the full address of a page of this site. */
export function CopyLink({ path }: { path: string }) {
    const [message, setMessage] = useState('');

    const copy = async () => {
        const link = `${window.location.origin}${path}`;

        try {
            await navigator.clipboard.writeText(link);
            setMessage('Link copied.');
        } catch {
            setMessage(`Your browser did not let us copy. The link is ${link}`);
        }
    };

    return (
        <div className="copy-link">
            <button type="button" onClick={() => void copy()} className="btn btn-line">
                Copy link
            </button>
            <p role="status" className="reading">
                {message}
            </p>
        </div>
    );
}
