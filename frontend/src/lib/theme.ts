export type ThemeName = 'dark' | 'light';

/** Night is the default; day is the reader's choice, kept in this browser. */
export const DEFAULT_THEME: ThemeName = 'dark';
export const THEME_STORAGE_KEY = 'afrourban-theme';

/**
 * Runs in <head> before the first paint, so a saved day theme never flashes
 * night first. Storage can be blocked, in which case the default stays.
 */
export const themeScript = `try{if(localStorage.getItem('${THEME_STORAGE_KEY}')==='light')document.documentElement.dataset.theme='light'}catch(e){}`;
