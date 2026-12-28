import react from '@vitejs/plugin-react';
import { defineConfig } from 'vitest/config';
import tsconfigPaths from 'vite-tsconfig-paths';

export default defineConfig({
    plugins: [tsconfigPaths(), react()],
    test: {
        environment: 'jsdom',
        // On, so that the tests of both features run. tests/unit/lib/quizzes-only.test.tsx turns it off.
        env: { NEXT_PUBLIC_EVENTS_AND_BRAND_SPACES_ENABLED: 'true' },
        setupFiles: ['./tests/vitest.setup.ts'],
        include: ['tests/unit/**/*.test.ts', 'tests/unit/**/*.test.tsx'],
        // next-auth imports `next/server` without an extension, which Node cannot resolve by itself.
        server: { deps: { inline: ['next-auth'] } },
    },
});