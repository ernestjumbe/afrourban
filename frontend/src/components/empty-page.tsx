import type { ReactNode } from 'react';

type EmptyPageProps = {
    title: string;
    body: string;
    /** Links to somewhere useful. */
    children?: ReactNode;
};

/** A page with nothing to list yet: says so, offers a way on, and shows bare threads. */
export function EmptyPage({ title, body, children }: EmptyPageProps) {
    return (
        <div className="empty-page">
            <div className="empty-page__intro">
                <h1 className="title">{title}</h1>
                <p className="reading">{body}</p>
                {children ? <div className="empty-page__actions">{children}</div> : null}
            </div>
            <div aria-hidden="true" className="empty-page__threads threads" />
        </div>
    );
}
