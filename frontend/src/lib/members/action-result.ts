import type { FollowState } from './schemas';

/** What a server action about another member answers. */
export type MemberActionResult = { ok: true; followState?: FollowState } | { ok: false; message: string };
