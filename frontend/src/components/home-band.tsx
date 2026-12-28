import type { ReactNode } from 'react';

type HomeBandProps = {
    title: string;
    body: string;
    /** One or two links, `btn` and then `btn btn-line`. They take the band's colours, so gold stays with the main button. */
    children: ReactNode;
};

/** Full-width band in the opposite of the current theme, at the end of the homepage. */
export function HomeBand({ title, body, children }: HomeBandProps) {
    return (
        <section className="home-band" aria-labelledby="home-band-title">
            <div className="page-width home-band__inner">
                <div className="home-band__text">
                    <h2 className="home-band__title" id="home-band-title">
                        {title}
                    </h2>
                    <p className="home-band__body">{body}</p>
                </div>
                <div className="home-band__actions">{children}</div>
            </div>
        </section>
    );
}
