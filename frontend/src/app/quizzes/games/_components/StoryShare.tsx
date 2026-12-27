'use client';

import { useCallback, useEffect, useState } from 'react';

import { FormMessage } from '@/components/account/form-message';

import type { LoadInTurn } from '../_lib/action-result';
import { gamePath } from '../_lib/game-code';
import { placeLabel } from '../_lib/ranking';
import type { GameState } from '../_lib/schemas';

type Story = { file: File; url: string; canShare: boolean };

const sendNow: LoadInTurn = (request) => request();

/** The ranking in one sentence, for people who cannot see the picture. */
function describe(state: GameState): string {
    const ranking = (state.results ?? [])
        .filter((result) => !result.has_left && result.place !== null)
        .map((result) => `${placeLabel(result.place!)} ${result.name}, ${result.correct_count ?? 0} of ${state.total_questions}`);

    return `Picture of the ranking of ${state.quiz.title}: ${ranking.join('; ')}.`;
}

/**
 * The story image. The file is loaded before anyone presses "Share image",
 * because browsers only open the share sheet right after a press.
 */
export function StoryShare({ state, send = sendNow }: { state: GameState; send?: LoadInTurn }) {
    const { code } = state;
    const [story, setStory] = useState<Story | null>(null);
    const [hasFailed, setHasFailed] = useState(false);

    const load = useCallback(async (): Promise<Story | null> => {
        try {
            const answer = await send<{ ok: true; picture: Blob }>(async () => {
                const response = await fetch(`${gamePath(code)}/story`, { redirect: 'manual' });

                return response.ok ? { ok: true, picture: await response.blob() } : { ok: false, message: '' };
            });

            if (!answer.ok) {
                return null;
            }

            const file = new File([answer.picture], `afrourban-quiz-${code}.png`, { type: 'image/png' });

            return { file, url: URL.createObjectURL(file), canShare: Boolean(navigator.canShare?.({ files: [file] })) };
        } catch {
            return null;
        }
    }, [code, send]);

    const show = useCallback((loaded: Story | null) => {
        setStory(loaded);
        setHasFailed(!loaded);
    }, []);

    useEffect(() => {
        let isGone = false;
        let url: string | undefined;

        void load().then((loaded) => {
            url = loaded?.url;

            if (!isGone) {
                show(loaded);
            } else if (url) {
                URL.revokeObjectURL(url);
            }
        });

        return () => {
            isGone = true;

            if (url) {
                URL.revokeObjectURL(url);
            }
        };
    }, [load, show]);

    const retry = () => {
        setHasFailed(false);
        void load().then(show);
    };

    const share = async () => {
        try {
            await navigator.share({ files: [story!.file] });
        } catch {
            // Closing the share sheet ends here too, and is not an error. "Save image" is always there.
        }
    };

    return (
        <section aria-labelledby="game-story-title" className="game-story">
            <h2 id="game-story-title" className="heading-sm">
                Share the result
            </h2>
            {story ? (
                <>
                    {/* eslint-disable-next-line @next/next/no-img-element -- made for this player and kept in the browser */}
                    <img src={story.url} alt={describe(state)} width={1080} height={1920} className="game-story__image" />
                    <div className="empty-page__actions">
                        {story.canShare ? (
                            <button type="button" onClick={() => void share()} className="btn">
                                Share image
                            </button>
                        ) : null}
                        <a href={story.url} download={story.file.name} className={story.canShare ? 'btn btn-line' : 'btn'}>
                            Save image
                        </a>
                    </div>
                    <p className="reading">Everyone&apos;s name and score are in the picture.</p>
                </>
            ) : hasFailed ? (
                <>
                    <FormMessage status="error" message="We could not make the picture. Try again in a moment." />
                    <button type="button" onClick={retry} className="btn btn-line">
                        Try again
                    </button>
                </>
            ) : (
                <div role="status" className="game-story__image threads">
                    <span className="sr-only">Making the picture…</span>
                </div>
            )}
        </section>
    );
}
