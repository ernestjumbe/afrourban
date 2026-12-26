import { readAccessToken } from '@/lib/api/access-token';
import { djangoSend } from '@/lib/api/django-client';

import { parseGameCode } from '../../_lib/game-code';
import { toPublicState } from '../../_lib/public-state';
import { GameStateSchema } from '../../_lib/schemas';

const NO_STORE = { 'Cache-Control': 'no-store' };

/**
 * `POST /quizzes/games/[code]/sync`: says that the player is still here and
 * returns the game as it is now. A route handler and not a server action,
 * because Next.js runs actions one after another and may refresh the page after
 * each. Without a usable login it answers 401 instead of going to the login page.
 */
export async function POST(_request: Request, { params }: { params: Promise<{ code: string }> }): Promise<Response> {
    const code = parseGameCode((await params).code);

    if (!code) {
        return Response.json({ code: 'not_found' }, { status: 404, headers: NO_STORE });
    }

    if (!(await readAccessToken())) {
        return Response.json({ code: 'not_signed_in' }, { status: 401, headers: NO_STORE });
    }

    const result = await djangoSend('POST', `/quizzes/games/${code}/sync/`, null, GameStateSchema);

    return result.ok
        ? Response.json(toPublicState(result.data), { headers: NO_STORE })
        : Response.json({ code: result.code ?? 'failed' }, { status: result.status, headers: NO_STORE });
}
