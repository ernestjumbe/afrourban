import type { PartSetting } from '@/lib/members/schemas';

/** The parts of a profile that a member can show to others, in the order of the page. */
export const PARTS: readonly { name: PartSetting; label: string }[] = [
    { name: 'show_solo_quizzes', label: 'Quizzes played alone' },
    { name: 'show_group_quizzes', label: 'Quizzes played with others' },
    { name: 'show_following', label: 'People you follow' },
    { name: 'show_followers', label: 'People who follow you' },
];
