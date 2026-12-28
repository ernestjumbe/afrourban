import type { ReactNode } from 'react';
import Link from 'next/link';

import { FormMessage } from '@/components/account/form-message';
import type { ApiResult } from '@/lib/api/django-client';
import { displayFontClass } from '@/lib/display-font';
import { pageHref } from '@/lib/pagination';

type ListIntroProps = {
    title: string;
    /** One line that says what is here. May be empty. */
    body: string;
    /** Beside the title on wide screens, below it on a phone. */
    aside?: ReactNode;
    children?: ReactNode;
};

/** Title, one line, and whatever goes beside or below them. */
export function ListIntro({ title, body, aside, children }: ListIntroProps) {
    return (
        <div className="list-page__intro">
            <div className="list-page__heading">
                <h1 className={`title ${displayFontClass(title)}`}>{title}</h1>
                {body ? <p className="reading">{body}</p> : null}
                {children}
            </div>
            {aside}
        </div>
    );
}

type ListSignInProps = {
    title: string;
    body: string;
    path: string;
    /** Something they can do without an account. */
    children?: ReactNode;
};

/** Shown instead of a list to visitors who are not signed in. */
export function ListSignIn({ title, body, path, children }: ListSignInProps) {
    return (
        <div className="list-page">
            <ListIntro title={title} body={body}>
                <div className="empty-page__actions">
                    <Link href={`/login?callbackUrl=${encodeURIComponent(path)}`} className="btn">
                        Log in
                    </Link>
                    <Link href="/registration" className="btn btn-line">
                        Create an account
                    </Link>
                </div>
            </ListIntro>
            {children}
        </div>
    );
}

type PageLinksProps = {
    path: string;
    page: number;
    filters?: Record<string, string>;
    /** The name of the page number in the address, when a page has several lists. The list's section has it as its `id`. */
    param?: string;
    label?: string;
    result: { next: string | null; previous: string | null };
};

/** Previous and next. Nothing when everything is on one page. */
export function PageLinks({ path, page, filters, param, label, result }: PageLinksProps) {
    if (!result.previous && !result.next) {
        return null;
    }

    return (
        <nav aria-label={label ? `Pages of ${label}` : 'Pages'} className="list-page__pages">
            {result.previous ? (
                <Link href={pageHref(path, page - 1, filters, param)} rel="prev" className="btn btn-line">
                    Previous
                </Link>
            ) : (
                <span />
            )}
            <span className="list-page__page">Page {page}</span>
            {result.next ? (
                <Link href={pageHref(path, page + 1, filters, param)} rel="next" className="btn btn-line">
                    Next
                </Link>
            ) : (
                <span />
            )}
        </nav>
    );
}

type ListPageProps<T> = {
    title: string;
    body: string;
    /** Path of the page, used for the previous and next links. */
    path: string;
    page: number;
    /** Query values the previous and next links must keep. */
    filters?: Record<string, string>;
    result: ApiResult<{ count: number; next: string | null; previous: string | null; results: T[] }>;
    aside?: ReactNode;
    /** Something to do besides reading the list, below the title. */
    action?: ReactNode;
    /** Shown when nothing matches at all. */
    empty?: ReactNode;
    /** Draws the items. Only called when there are some. */
    renderItems: (items: T[]) => ReactNode;
    /** Below the list and its page links. */
    children?: ReactNode;
};

/** A titled, paginated list: the woven items, or what went wrong. */
export function ListPage<T>({ title, body, path, page, filters, result, aside, action, empty, renderItems, children }: ListPageProps<T>) {
    return (
        <div className="list-page">
            <ListIntro title={title} body={body} aside={aside}>
                {action ? <div className="empty-page__actions">{action}</div> : null}
            </ListIntro>
            {!result.ok ? (
                <FormMessage status="error" message={result.message} />
            ) : result.data.count === 0 && empty ? (
                empty
            ) : result.data.results.length === 0 ? (
                <p className="reading">
                    There is nothing on this page.{' '}
                    <Link href={pageHref(path, 1, filters)} className="text-link">
                        Back to the first page
                    </Link>
                </p>
            ) : (
                <>
                    {renderItems(result.data.results)}
                    <PageLinks path={path} page={page} filters={filters} result={result.data} />
                </>
            )}
            {children}
        </div>
    );
}
