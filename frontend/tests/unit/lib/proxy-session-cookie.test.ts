// @vitest-environment node
import { NextRequest, NextResponse } from 'next/server';
import { describe, expect, it, vi } from 'vitest';

vi.mock('@/auth', () => ({ auth: vi.fn(), isAuthConfigured: vi.fn(() => true) }));

import { forwardRefreshedSessionCookie } from '@/proxy';

function passThrough(request: NextRequest): NextResponse {
    return NextResponse.next({ request: { headers: new Headers(request.headers) } });
}

describe('forwardRefreshedSessionCookie', () => {
    it('replaces the stale session cookie in the forwarded request', () => {
        const request = new NextRequest('http://localhost/account/profile', {
            headers: { cookie: 'theme=dark; authjs.session-token=old' },
        });
        const response = passThrough(request);

        response.headers.append('set-cookie', 'authjs.session-token=new; Path=/; HttpOnly; SameSite=Lax');
        forwardRefreshedSessionCookie(request, response);

        expect(response.headers.get('x-middleware-request-cookie')).toBe('theme=dark; authjs.session-token=new');
        expect(response.headers.get('x-middleware-override-headers')?.split(',')).toContain('cookie');
    });

    it('drops session chunks that Auth.js expires', () => {
        const request = new NextRequest('http://localhost/account', {
            headers: { cookie: '__Secure-authjs.session-token.0=a; __Secure-authjs.session-token.1=b' },
        });
        const response = passThrough(request);

        response.headers.append('set-cookie', '__Secure-authjs.session-token=whole; Path=/; Secure');
        response.headers.append('set-cookie', '__Secure-authjs.session-token.0=; Path=/; Max-Age=0');
        response.headers.append('set-cookie', '__Secure-authjs.session-token.1=; Path=/; Max-Age=0');
        forwardRefreshedSessionCookie(request, response);

        expect(response.headers.get('x-middleware-request-cookie')).toBe('__Secure-authjs.session-token=whole');
    });

    it('leaves responses alone when no session cookie was written', () => {
        const request = new NextRequest('http://localhost/', { headers: { cookie: 'authjs.session-token=same' } });
        const response = passThrough(request);

        response.headers.append('set-cookie', 'other=1; Path=/');
        forwardRefreshedSessionCookie(request, response);

        expect(response.headers.get('x-middleware-request-cookie')).toBe('authjs.session-token=same');
    });

    it('ignores redirects, which forward no request headers', () => {
        const request = new NextRequest('http://localhost/account');
        const response = NextResponse.redirect('http://localhost/login');

        response.headers.append('set-cookie', 'authjs.session-token=new; Path=/');
        forwardRefreshedSessionCookie(request, response);

        expect(response.headers.get('x-middleware-request-cookie')).toBeNull();
    });
});
