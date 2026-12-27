'use server';

import { revalidatePath } from 'next/cache';
import { z } from 'zod';

import { djangoSend, type ApiFailure } from '@/lib/api/django-client';
import type { MemberActionResult } from '@/lib/members/action-result';
import { parseUsername } from '@/lib/members/paths';
import { FollowResultSchema } from '@/lib/members/schemas';

import { REPORT_NOTE_MAX, REPORT_REASONS, type ReportReason } from './_lib/report';

/*
 * Everything one member does about another. Each action takes the username and
 * runs only on the Next.js server. Whether it is allowed is decided by Django.
 */

const GONE = 'This member is not here any more.';

/** Pages that list people and change when a request, a follower or a block does. */
const LIST_PATHS = ['/account/followers', '/account/privacy', '/notifications'];

const ReportSchema = z.object({
    reason: z.enum(REPORT_REASONS.map(({ value }) => value) as [ReportReason, ...ReportReason[]]),
    note: z.string().trim().max(REPORT_NOTE_MAX),
});

function refused(failure: ApiFailure): MemberActionResult {
    return { ok: false, message: failure.status === 404 ? GONE : failure.message };
}

/** The username as part of an API path. Server actions can be called with anything. */
function pathPart(username: unknown): string | null {
    const parsed = typeof username === 'string' ? parseUsername(encodeURIComponent(username)) : null;

    return parsed ? encodeURIComponent(parsed) : null;
}

async function changeFollow(method: 'POST' | 'DELETE', username: string): Promise<MemberActionResult> {
    const part = pathPart(username);

    if (!part) {
        return { ok: false, message: GONE };
    }

    const result = await djangoSend(method, `/members/${part}/follow/`, null, FollowResultSchema);

    return result.ok ? { ok: true, followState: result.data.follow_state } : refused(result);
}

async function change(method: 'POST' | 'DELETE', path: (part: string) => string, username: string): Promise<MemberActionResult> {
    const part = pathPart(username);

    if (!part) {
        return { ok: false, message: GONE };
    }

    const result = await djangoSend(method, path(part), null);

    if (!result.ok) {
        return refused(result);
    }

    LIST_PATHS.forEach((listPath) => revalidatePath(listPath));

    return { ok: true };
}

/** Follow, or ask to follow a private member. */
export async function followAction(username: string): Promise<MemberActionResult> {
    return changeFollow('POST', username);
}

/** Stop following, or withdraw the request. */
export async function unfollowAction(username: string): Promise<MemberActionResult> {
    return changeFollow('DELETE', username);
}

export async function blockAction(username: string): Promise<MemberActionResult> {
    return change('POST', (part) => `/members/${part}/block/`, username);
}

export async function unblockAction(username: string): Promise<MemberActionResult> {
    return change('DELETE', (part) => `/members/${part}/block/`, username);
}

export async function acceptAction(username: string): Promise<MemberActionResult> {
    return change('POST', (part) => `/members/me/requests/${part}/accept/`, username);
}

export async function declineAction(username: string): Promise<MemberActionResult> {
    return change('POST', (part) => `/members/me/requests/${part}/decline/`, username);
}

export async function removeFollowerAction(username: string): Promise<MemberActionResult> {
    return change('DELETE', (part) => `/members/me/followers/${part}/`, username);
}

/** Tell staff about a profile. The member is not told. */
export async function reportAction(username: string, report: { reason: string; note: string }): Promise<MemberActionResult> {
    const part = pathPart(username);
    const parsed = ReportSchema.safeParse(report);

    if (!part) {
        return { ok: false, message: GONE };
    }

    if (!parsed.success) {
        return { ok: false, message: `Choose what is wrong, and keep the note under ${REPORT_NOTE_MAX} characters.` };
    }

    const result = await djangoSend('POST', `/members/${part}/report/`, parsed.data);

    return result.ok ? { ok: true } : refused(result);
}
