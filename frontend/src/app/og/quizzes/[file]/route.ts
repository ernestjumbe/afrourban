import { getPublicQuiz, quizShare } from '@/app/quizzes/_lib/share';
import { quizPattern, quizTopic } from '@/lib/topics';

import { renderItemCard } from '../../_lib/render';

/** `/og/quizzes/<id>.png` */
export async function GET(_request: Request, { params }: { params: Promise<{ file: string }> }) {
    return renderItemCard(
        (await params).file,
        getPublicQuiz,
        (quiz) => {
            const topic = quizTopic(quiz.tags.map((tag) => tag.name));

            return { ...quizShare(quiz), item: { topic, pattern: quizPattern(topic), fill: true } };
        },
        'quiz',
    );
}
