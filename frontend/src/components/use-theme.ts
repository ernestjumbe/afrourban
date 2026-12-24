'use client';

import { useLayoutEffect, useSyncExternalStore } from 'react';

import { DEFAULT_THEME, THEME_STORAGE_KEY, type ThemeName } from '@/lib/theme';

const listeners = new Set<() => void>();

function subscribe(listener: () => void) {
    listeners.add(listener);

    return () => {
        listeners.delete(listener);
    };
}

function readTheme(): ThemeName {
    return document.documentElement.dataset.theme === 'light' ? 'light' : 'dark';
}

function setTheme(theme: ThemeName) {
    document.documentElement.dataset.theme = theme;

    try {
        localStorage.setItem(THEME_STORAGE_KEY, theme);
    } catch {
        // Storage can be blocked. The choice then lasts until the page reloads.
    }

    listeners.forEach((listener) => listener());
}

/** Put a saved day theme back when React has rebuilt `<html>` without it. */
function restoreSavedTheme() {
    try {
        if (localStorage.getItem(THEME_STORAGE_KEY) !== 'light' || readTheme() === 'light') {
            return;
        }
    } catch {
        return;
    }

    document.documentElement.dataset.theme = 'light';
    listeners.forEach((listener) => listener());
}

/** Current theme, read from `data-theme` on `<html>`, and a switch between night and day. */
export function useTheme() {
    const theme = useSyncExternalStore(subscribe, readTheme, () => DEFAULT_THEME);

    // The head script covers normal loads. It does not run again when React renders the
    // whole document in the browser, as it does for `notFound()` in a dynamic route.
    useLayoutEffect(restoreSavedTheme, []);

    return {
        theme,
        toggleTheme: () => setTheme(theme === 'dark' ? 'light' : 'dark'),
    };
}
