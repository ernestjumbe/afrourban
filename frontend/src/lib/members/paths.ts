/** Address of a member's profile page, or of a page below it. */
export function memberPath(username: string, page: '' | 'quizzes' | 'following' | 'followers' = ''): string {
    const path = `/members/${encodeURIComponent(username)}`;

    return page ? `${path}/${page}` : path;
}

/** The username in an address, or null when it cannot be one. Only dots would lead to another path. */
export function parseUsername(value: string): string | null {
    try {
        const username = decodeURIComponent(value);

        return username.length <= 255 && !/^\.*$/.test(username) && !username.includes('/') ? username : null;
    } catch {
        return null;
    }
}
