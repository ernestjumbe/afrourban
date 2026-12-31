import { z } from 'zod';

import { QuizTagSchema } from '@/lib/quiz-tag';

import { ChoiceSchema, QuestionImageSchema } from '../../_lib/schemas';

/** The answers of the game endpoints: `backend/apps/quizzes/game_serializers.py`. */

const GameQuizSchema = z.object({
    id: z.number().int(),
    title: z.string(),
    question_count: z.number().int(),
    tags: z.array(QuizTagSchema),
});

const GameStatusSchema = z.enum(['lobby', 'playing', 'finished', 'closed']);

/** What someone who is not playing sees. Names and numbers are only there while the game is a lobby. */
export const GamePreviewSchema = z.object({
    view: z.literal('preview'),
    code: z.string(),
    status: GameStatusSchema,
    quiz: GameQuizSchema,
    host_name: z.string().nullable(),
    player_count: z.number().int().nullable(),
    max_players: z.number().int(),
    can_join: z.boolean(),
    my_status: z.enum(['left', 'removed']).nullable(),
    /** Null when the player has no name to show yet: others then see `Player` and a number. */
    my_name: z.string().nullable(),
});

export type GamePreview = z.infer<typeof GamePreviewSchema>;

const GamePlayerSchema = z.object({
    id: z.number().int(),
    name: z.string(),
    seat: z.number().int(),
    is_host: z.boolean(),
    is_away: z.boolean(),
    has_answered: z.boolean(),
    can_be_reported: z.boolean(),
});

export type GamePlayer = z.infer<typeof GamePlayerSchema>;

const GameResultSchema = z.object({
    player_id: z.number().int(),
    name: z.string(),
    place: z.number().int().nullable(),
    correct_count: z.number().int().nullable(),
    answer_time_ms: z.number().int().nullable(),
    has_left: z.boolean(),
    /** Null for the player, for staff and for anyone without a page to open. Missing from an older API. */
    member: z
        .object({ username: z.string(), is_private: z.boolean(), follow_state: z.enum(['none', 'requested', 'following', 'self']) })
        .nullable()
        .optional(),
});

export type GameResult = z.infer<typeof GameResultSchema>;

/** What a player sees. It never says which answer is right. */
export const GameStateSchema = z.object({
    view: z.literal('player'),
    code: z.string(),
    status: GameStatusSchema,
    closed_reason: z.string(),
    phase: z.enum(['lobby', 'countdown', 'question', 'finished', 'closed']),
    phase_ends_in_ms: z.number().nullable(),
    quiz: GameQuizSchema,
    position: z.number().int().nullable(),
    total_questions: z.number().int(),
    max_players: z.number().int(),
    me: z.object({
        player_id: z.number().int(),
        is_host: z.boolean(),
        has_answered: z.boolean(),
        selected_choice_id: z.number().int().nullable(),
        attempt_id: z.number().int().nullable(),
    }),
    players: z.array(GamePlayerSchema),
    question: QuestionImageSchema
        .extend({
            id: z.number().int(),
            text: z.string(),
            time_limit_seconds: z.number().int(),
            choices: z.array(ChoiceSchema),
        })
        .nullable(),
    results: z.array(GameResultSchema).nullable(),
});

export type GameState = z.infer<typeof GameStateSchema>;

export const GameViewSchema = z.discriminatedUnion('view', [GamePreviewSchema, GameStateSchema]);

export type GameView = z.infer<typeof GameViewSchema>;
