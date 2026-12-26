import { ImageResponse } from 'next/og';

import { loadShareAssets } from '@/app/og/_lib/render';
import { STORY_IMAGE_SIZE, StoryCard } from '@/app/og/_lib/StoryCard';
import { readAccessToken } from '@/lib/api/access-token';
import { djangoGet } from '@/lib/api/django-client';
import { getRuntimeConfig } from '@/lib/env';
import { quizPattern, quizTopic } from '@/lib/topics';

import { parseGameCode } from '../../_lib/game-code';
import { isWinner, placeLabel } from '../../_lib/ranking';
import { GameViewSchema } from '../../_lib/schemas';
import { storyName } from '../../_lib/story-name';
import { storyFacts, storyHeadline } from '../../_lib/story-words';

const PRIVATE = { 'Cache-Control': 'private, no-store' };

/** `/quizzes/games/[code]/story`: the ranking as a picture. Only for players who finished the game. */
export async function GET(_request: Request, { params }: { params: Promise<{ code: string }> }): Promise<Response> {
    const code = parseGameCode((await params).code);
    const game = code && (await readAccessToken()) ? await djangoGet(`/quizzes/games/${code}/`, GameViewSchema) : null;

    if (game && !game.ok && game.status !== 404) {
        return new Response(null, { status: game.status, headers: PRIVATE });
    }

    // Someone who left, or never played, gets the preview.
    if (!game?.ok || game.data.view !== 'player' || !game.data.results) {
        return new Response(null, { status: 404, headers: PRIVATE });
    }

    const { quiz, players, results, total_questions: total } = game.data;
    const topic = quizTopic(quiz.tags.map((tag) => tag.name));
    const { fonts, logos } = await loadShareAssets();
    const rows = results
        .filter((result) => !result.has_left && result.place !== null)
        .map((result, index) => ({
            place: placeLabel(result.place ?? index + 1),
            name: storyName(result.name, players.find((player) => player.id === result.player_id)?.seat ?? index + 1),
            score: `${result.correct_count ?? 0} of ${total}`,
            isWinner: isWinner(result),
        }));

    return new ImageResponse(
        (
            <StoryCard
                // Gold is the one background that takes dark text.
                logo={topic === 'topic-food' ? logos.ink : logos.white}
                headline={storyHeadline(rows)}
                title={quiz.title}
                facts={storyFacts(game.data, rows.length)}
                rows={rows}
                address={`${new URL(getRuntimeConfig().siteUrl).host}/quizzes/${quiz.id}`}
                topic={topic}
                pattern={quizPattern(topic)}
            />
        ),
        { ...STORY_IMAGE_SIZE, fonts, headers: PRIVATE },
    );
}
