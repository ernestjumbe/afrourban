import { countDailyEvent } from '@/app/quizzes/_lib/daily-events';

/**
 * `POST /api/question-of-the-day/shown`: sent once by the browser when a visitor
 * gets the question. A route and not a server action, because the browser sends
 * actions one after the other and the visitor's answer would have to wait.
 */
export async function POST(request: Request): Promise<Response> {
    const body: unknown = await request.json().catch(() => null);
    const questionId = typeof body === 'object' && body !== null && 'questionId' in body ? body.questionId : null;

    await countDailyEvent(questionId, 'shown');

    return new Response(null, { status: 204, headers: { 'Cache-Control': 'no-store' } });
}
