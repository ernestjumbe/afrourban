import type { MemberProfile, MemberSummary, Privacy, QuizRow } from '@/lib/members/schemas';

export function member(changes: Partial<MemberSummary> = {}): MemberSummary {
    return { username: 'amara', name: 'Amara Okafor', avatar: null, avatar_small: null, is_private: false, follow_state: 'none', ...changes };
}

export function quizRow(changes: Partial<QuizRow> = {}): QuizRow {
    return {
        quiz_id: 4,
        title: 'Highlife legends',
        tags: [{ id: 2, name: 'Music' }],
        best_correct: 8,
        best_total: 10,
        last_played_at: '2026-12-26T12:00:00Z',
        best_place: null,
        best_place_of: null,
        ...changes,
    };
}

export function profile(changes: Partial<MemberProfile> = {}): MemberProfile {
    return { ...member(), bio: null, solo_quizzes: null, group_quizzes: null, following: null, followers: null, settings: null, ...changes };
}

export function privacy(changes: Partial<Privacy> = {}): Privacy {
    return {
        username: 'kwame',
        is_private: false,
        is_locked: false,
        show_solo_quizzes: false,
        show_group_quizzes: false,
        show_following: false,
        show_followers: false,
        follower_count: 0,
        request_count: 0,
        ...changes,
    };
}

export const listOf = <T>(results: T[], count = results.length) => ({ count, next: null, previous: null, results });
export const ok = (data: unknown) => ({ ok: true as const, status: 200, data: data as never });
export const failed = (status: number, code?: string, message = 'Not found.') => ({ ok: false as const, status, fieldErrors: {}, message, code });
