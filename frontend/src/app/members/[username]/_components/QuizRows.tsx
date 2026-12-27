import Link from 'next/link';

import { placeLabel } from '@/app/quizzes/games/_lib/ranking';
import { displayFontClass } from '@/lib/display-font';
import type { QuizRow } from '@/lib/members/schemas';
import { quizTopic } from '@/lib/topics';

const DAY = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });

/** `Best: 8 of 10 right. Best place: 1st of 4 players`. Two sentences, because they can come from different games. */
function bestLine(row: QuizRow): string {
    const place = row.best_place && row.best_place_of ? `. Best place: ${placeLabel(row.best_place)} of ${row.best_place_of} ${row.best_place_of === 1 ? 'player' : 'players'}` : '';

    return `Best: ${row.best_correct} of ${row.best_total} right${place}`;
}

/** Quizzes someone played, one row for each. Not `QuizBlocks`: there, width means the number of questions. */
export function QuizRows({ quizzes }: { quizzes: QuizRow[] }) {
    return (
        <ul className="rows">
            {quizzes.map((row) => (
                <li key={row.quiz_id} className={`row ${quizTopic(row.tags.map((tag) => tag.name))}`}>
                    <span aria-hidden="true" className="row__mark" />
                    <Link href={`/quizzes/${row.quiz_id}`} className={`row__title block-link ${displayFontClass(row.title)}`}>
                        {row.title}
                    </Link>
                    <span className="row__note">
                        {bestLine(row)}. Last played {DAY.format(new Date(row.last_played_at))}
                    </span>
                </li>
            ))}
        </ul>
    );
}
