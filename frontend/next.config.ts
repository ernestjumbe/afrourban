import type { NextConfig } from 'next';

const nextConfig: NextConfig = {
    output: 'standalone',
    // Playwright drives the dev server through 127.0.0.1; without this Next blocks
    // its dev resources for that host and pages never hydrate.
    allowedDevOrigins: ['127.0.0.1'],
};

export default nextConfig;
