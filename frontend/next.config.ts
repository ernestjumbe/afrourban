import type { NextConfig } from 'next';

const nextConfig: NextConfig = {
    output: 'standalone',
    // Source maps, and IDs that match them to the code, so that Sentry can show readable lines.
    // The release workflow uploads the maps, and the Dockerfile keeps them out of the image.
    productionBrowserSourceMaps: true,
    turbopack: { debugIds: true },
    // Playwright drives the dev server through 127.0.0.1; without this Next blocks
    // its dev resources for that host and pages never hydrate.
    allowedDevOrigins: ['127.0.0.1'],
    // Next sends tags late, in the body, to readers it does not know as bots. Many link
    // previews are not on its list, so every page waits for its tags.
    htmlLimitedBots: /.*/,
};

export default nextConfig;
