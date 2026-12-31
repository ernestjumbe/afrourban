'use client';

import { useCallback, useEffect, useRef, useState } from 'react';

import type { QuestionImageData } from '../_lib/schemas';
import { Clock, secondsUntil, useSecondsLeft } from './Countdown';

/** The clock of the open question: when it ends (null while not known), and how many seconds it started with. */
export type QuestionClock = { endsAt: number | null; limit: number };

type QuestionImageProps = {
    question: QuestionImageData;
    /** Give it while the clock of this question is running. */
    clock?: QuestionClock;
    /** Only once the question is answered: it can hint at the answer. */
    credit?: string | null;
    isLazy?: boolean;
};

/** The image of a question. Pressing it opens it over the whole page. Nothing without an image. */
export function QuestionImage({ question, clock, credit, isLazy = false }: QuestionImageProps) {
    const [isOpen, setIsOpen] = useState(false);
    /** The page already shows every pixel, so a larger view would show nothing more. */
    const [isWhole, setIsWhole] = useState(false);
    const { image_url: large, image_small_url: small } = question;
    const description = question.image_description ?? '';

    const measure = useCallback((image: HTMLImageElement | null) => {
        // On a page from the server the image can be there before React is, and then `onLoad` never runs.
        if (image?.complete && image.naturalWidth > 0) {
            setIsWhole(image.naturalWidth <= image.clientWidth);
        }
    }, []);

    if (!large) {
        return null;
    }

    return (
        <figure className="question-image">
            {/* The space stays the same whatever is in it, so nothing below moves. */}
            <div className="question-image__space">
                <div className="question-image__press">
                    {/* One file, not a `srcSet`: with a choice the browser no longer knows how large the image really is,
                        and small images would be stretched. */}
                    {/* eslint-disable-next-line @next/next/no-img-element -- media is served by the external Django host */}
                    <img
                        ref={measure}
                        src={small ?? large}
                        alt={description}
                        loading={isLazy ? 'lazy' : 'eager'}
                        fetchPriority={isLazy ? 'auto' : 'high'}
                        onLoad={(event) => measure(event.currentTarget)}
                    />
                    {isWhole ? null : (
                        <button type="button" onClick={() => setIsOpen(true)}>
                            Enlarge image
                        </button>
                    )}
                </div>
            </div>
            {credit ? <figcaption>{credit}</figcaption> : null}
            {isOpen ? <LargeImage src={large} description={description} clock={clock} onClose={() => setIsOpen(false)} /> : null}
        </figure>
    );
}

/** The rest of the page is out of reach behind the larger view, so the time is here too. */
function TimeLeft({ endsAt, limit }: QuestionClock) {
    const [initial] = useState(() => (endsAt === null ? limit : secondsUntil(endsAt)));
    const left = useSecondsLeft(endsAt, initial);

    return <Clock left={left} limit={limit} initial={initial} />;
}

type LargeImageProps = { src: string; description: string; clock?: QuestionClock; onClose: () => void };

function LargeImage({ src, description, clock, onClose }: LargeImageProps) {
    const dialogRef = useRef<HTMLDialogElement>(null);
    const areaRef = useRef<HTMLDivElement>(null);
    /** Whether the file has more pixels than fit on the screen. */
    const [canZoom, setCanZoom] = useState(false);
    const [isZoomed, setIsZoomed] = useState(false);

    useEffect(() => {
        const dialog = dialogRef.current;

        // showModal keeps focus inside, closes on Escape and returns focus; jsdom does not have it.
        if (dialog && !dialog.open) {
            dialog.showModal?.();
        }
    }, []);

    // Start in the middle of the image, not in its corner.
    useEffect(() => {
        const area = areaRef.current;

        if (area && isZoomed) {
            area.scrollLeft = (area.scrollWidth - area.clientWidth) / 2;
            area.scrollTop = (area.scrollHeight - area.clientHeight) / 2;
        }
    }, [isZoomed]);

    return (
        <dialog ref={dialogRef} className="image-dialog" aria-label="Enlarged image" onClose={onClose}>
            <div className="image-dialog__bar">
                <button type="button" className="btn btn-line" onClick={() => dialogRef.current?.close()}>
                    Close
                </button>
                {canZoom ? (
                    <button type="button" className="btn btn-line" onClick={() => setIsZoomed((value) => !value)}>
                        {isZoomed ? 'Fit to screen' : 'Zoom in'}
                    </button>
                ) : null}
                {clock ? <TimeLeft {...clock} /> : null}
            </div>
            <div ref={areaRef} className={`image-dialog__area ${isZoomed ? 'is-zoomed' : ''}`} tabIndex={0} role="region" aria-label="Image, scroll to move around">
                {/* eslint-disable-next-line @next/next/no-img-element -- media is served by the external Django host */}
                <img src={src} alt={description} onLoad={({ currentTarget: image }) => setCanZoom(image.naturalWidth > image.clientWidth)} />
            </div>
        </dialog>
    );
}
