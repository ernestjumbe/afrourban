import '@testing-library/jest-dom/vitest';
import { cleanup } from '@testing-library/react';
import { afterEach } from 'vitest';

// Vitest runs without `globals`, so Testing Library cannot register its own cleanup.
// Unmount after every test: a tree left mounted can let React run scheduled work after
// the file's jsdom is torn down ("window is not defined" in CI).
afterEach(() => {
    cleanup();
});
