type LogoProps = {
    /** `lockup`: symbol beside the name, for the header. `stacked`: the full logo. */
    variant: 'lockup' | 'stacked';
};

const FILES = {
    lockup: { name: 'lockup', width: 124, height: 34 },
    stacked: { name: 'logo-stacked', width: 95, height: 88 },
};

/**
 * The AfroUrban logo in white for night and ink for day. Both are in the page
 * and `data-theme` shows one, so the server and browser render the same thing.
 * Decorative here: the link around it carries the name.
 */
export function Logo({ variant }: LogoProps) {
    const { name, width, height } = FILES[variant];

    return (
        <>
            {/* eslint-disable @next/next/no-img-element -- small static SVGs gain nothing from next/image */}
            <img src={`/brand/${name}-white.svg`} alt="" width={width} height={height} className="logo logo--night" />
            <img src={`/brand/${name}-ink.svg`} alt="" width={width} height={height} className="logo logo--day" />
            {/* eslint-enable @next/next/no-img-element */}
        </>
    );
}
