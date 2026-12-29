import { EVENTS_AND_BRAND_SPACES_ENABLED } from '@/lib/features';
import { siteShell } from '@/lib/site-config';

export type SharePage = {
    /** Page title: the browser tab, `og:title` and, without a `headline`, the image. */
    title: string;
    description: string;
    /** Address without any query, so tokens and searches never reach a tag. Left out when there is no single one. */
    path?: string;
    /** Larger words for the image, when the title is too plain. */
    headline?: string;
    /** The call to action on the image. Say what happens, as on any button. */
    action: string;
};

/**
 * What each page says when its link is shared. Every key is also an image at
 * `/og/<key>.png`. A quiz, event or business uses its own name instead, and
 * falls back to the entry here when it cannot be loaded.
 */
export const SHARE_PAGES = {
    home: {
        title: `${siteShell.wordmark}: ${siteShell.tagline}`,
        description: siteShell.description,
        path: '/',
        headline: '54 countries. How many do you know?',
        action: 'Try a quiz',
    },
    quizzes: {
        title: 'Quizzes',
        description: 'Short quizzes about Africa and African lives around the world.',
        path: '/quizzes',
        headline: 'Got a few minutes? Play a quiz.',
        action: 'Pick a quiz',
    },
    quiz: {
        title: 'Quiz',
        description: 'A short quiz about Africa and African lives around the world.',
        headline: 'How much do you know?',
        action: 'Play this quiz',
    },
    'quiz-attempt': {
        title: 'Play a quiz',
        description: 'One question at a time, each with a time limit.',
        action: 'Play now',
    },
    'quiz-game': {
        title: 'Join my quiz',
        description: 'Play a quiz together, live, with up to six people.',
        action: 'Join the game',
    },
    'quiz-join': {
        title: 'Join a game',
        description: 'Play a quiz together, live, with up to six people.',
        path: '/quizzes/join',
        headline: 'Got a code? Come and play.',
        action: 'Join a game',
    },
    events: {
        title: 'Events',
        description: 'African events, wherever they are held.',
        path: '/events',
        headline: 'Looking for somewhere to go?',
        action: 'Find an event',
    },
    event: {
        title: 'Event',
        description: 'An African event on AfroUrban.',
        headline: 'See what is on',
        action: 'See this event',
    },
    'brand-spaces': {
        title: 'Brand Spaces',
        description: 'Brand Spaces for African-owned and African-inspired businesses, wherever they are.',
        path: '/brand-spaces',
        headline: 'Places to eat, shop and get your hair done',
        action: 'Find a Brand Space',
    },
    'brand-space': {
        title: 'Brand Space',
        description: 'The Brand Space of an African-owned or African-inspired business on AfroUrban.',
        headline: 'Get to know a Brand Space',
        action: 'See this Brand Space',
    },
    search: {
        title: 'Search',
        description: EVENTS_AND_BRAND_SPACES_ENABLED ? 'Find events, Brand Spaces, quizzes and people by word, place or date.' : 'Find quizzes and people.',
        path: '/search',
        headline: 'What are you looking for?',
        action: 'Start a search',
    },
    registration: {
        title: 'Create your account',
        description: EVENTS_AND_BRAND_SPACES_ENABLED
            ? 'Join AfroUrban to play quizzes, find events and add your Brand Space. Free, takes a minute.'
            : 'Join AfroUrban to play quizzes, on your own or live with others. Free, takes a minute.',
        path: '/registration',
        headline: EVENTS_AND_BRAND_SPACES_ENABLED ? 'Play, go out, be found' : 'Play on your own or together',
        action: 'Create your account',
    },
    'email-verification': {
        title: 'Verify your email',
        description: 'Confirm your email address to activate your AfroUrban account.',
        path: '/registration/email-verification',
        headline: 'One step left',
        action: 'Verify your email',
    },
    login: {
        title: 'Log in',
        description: 'Log in to AfroUrban with your passkey or your email and password.',
        path: '/login',
        headline: 'Welcome back',
        action: 'Log in',
    },
    'password-reset': {
        title: 'Reset your password',
        description: 'Get a link to set a new AfroUrban password.',
        path: '/password-reset',
        action: 'Get a reset link',
    },
    'password-reset-confirm': {
        title: 'Set a new password',
        description: 'Set a new password for your AfroUrban account.',
        path: '/password-reset/confirm',
        action: 'Choose a password',
    },
    'keep-account': {
        title: 'Keep your account',
        description: 'Cancel a scheduled AfroUrban account deletion.',
        path: '/account-deletion/cancel',
        action: 'Cancel the deletion',
    },
    terms: {
        title: 'Terms of Service',
        description: 'The terms for using AfroUrban.',
        path: '/legal/terms',
        action: 'Read the terms',
    },
    privacy: {
        title: 'Privacy Policy',
        description: 'What AfroUrban does with your personal data.',
        path: '/legal/privacy',
        action: 'Read the policy',
    },
    cookies: {
        title: 'Cookie Policy',
        description: 'How AfroUrban uses cookies.',
        path: '/legal/cookies',
        action: 'Read the policy',
    },
    'accept-terms': {
        title: 'Updated Terms of Service',
        description: 'Read and accept the new terms to keep using AfroUrban.',
        path: '/legal/accept',
        action: 'Read and accept',
    },
    // Names nobody: a shared link must not say who has an account.
    member: {
        title: 'Profile',
        description: 'Log in to see what this member shares.',
        headline: 'See this profile on AfroUrban',
        action: 'See the profile',
    },
    'member-list': {
        title: 'Profile list',
        description: 'Part of a profile on AfroUrban. Log in to see it.',
        headline: 'Quizzes and people on a profile',
        action: 'See the list',
    },
    notifications: {
        title: 'Notifications',
        description: EVENTS_AND_BRAND_SPACES_ENABLED
            ? 'Invites, follow requests, new followers and changes to bookmarked events on AfroUrban.'
            : 'Invites, follow requests and new followers on AfroUrban.',
        path: '/notifications',
        action: 'See what is new',
    },
    'account-followers': {
        title: 'Followers',
        description: 'Who follows you on AfroUrban, and who you follow.',
        path: '/account/followers',
        headline: 'Your followers',
        action: 'See your followers',
    },
    'account-privacy': {
        title: 'Privacy',
        description: 'Choose who sees your AfroUrban profile and what is on it.',
        path: '/account/privacy',
        headline: 'Your privacy',
        action: 'Choose what people see',
    },
    // Says nothing about a person or their quizzes.
    'account-quizzes': {
        title: 'Saved quizzes',
        description: 'AfroUrban keeps your list, so that you can find every quiz again.',
        path: '/account/quizzes',
        headline: 'Found a quiz you like? Bookmark it.',
        action: 'Open saved quizzes',
    },
    // Says nothing about a person or their events.
    'account-events': {
        title: 'Saved events',
        description: 'AfroUrban keeps your list, so that you can find every event again.',
        path: '/account/events',
        headline: 'Found an event you like? Bookmark it.',
        action: 'Open saved events',
    },
    hosting: {
        title: 'Hosting',
        description: 'The events you hold on AfroUrban, for yourself or for your Brand Space.',
        path: '/account/hosting',
        headline: 'Your events',
        action: 'See your events',
    },
    'new-event': {
        title: 'Create an event',
        description: 'Put an event on AfroUrban, at a place in any country or online.',
        path: '/account/hosting/new',
        headline: 'Got something on? Tell people.',
        action: 'Create an event',
    },
    'edit-event': {
        title: 'Edit event',
        description: 'Change what people see about your event on AfroUrban.',
        headline: 'Keep your event up to date',
        action: 'Edit your event',
    },
    account: {
        title: 'Account',
        description: EVENTS_AND_BRAND_SPACES_ENABLED ? 'Your AfroUrban profile, Brand Spaces and settings.' : 'Your AfroUrban profile and settings.',
        path: '/account',
        action: 'Open your account',
    },
    profile: {
        title: 'Profile',
        description: 'Your name, picture and details on AfroUrban.',
        path: '/account/profile',
        headline: 'Your profile',
        action: 'Edit your profile',
    },
    'your-brand-spaces': {
        title: 'Your Brand Spaces',
        description: 'The Brand Spaces you run on AfroUrban.',
        path: '/account/brand-spaces',
        headline: 'Your Brand Spaces',
        action: 'Manage them',
    },
    'new-brand-space': {
        title: 'Add a Brand Space',
        description: 'Give your business, crew or community a Brand Space on AfroUrban, from any country.',
        path: '/account/brand-spaces/new',
        headline: 'Put your Brand Space on AfroUrban',
        action: 'Add your Brand Space',
    },
    'edit-brand-space': {
        title: 'Edit Brand Space',
        description: 'Change what people see about your Brand Space on AfroUrban.',
        headline: 'Keep your details up to date',
        action: 'Edit your Brand Space',
    },
    settings: {
        title: 'Settings',
        description: 'Change your AfroUrban username or password.',
        path: '/account/settings',
        headline: 'Your settings',
        action: 'Change your settings',
    },
    'account-settings': {
        title: 'Account settings',
        description: 'Delete your AfroUrban account.',
        path: '/settings/account',
        action: 'Open account settings',
    },
    'not-found': {
        title: 'Page not found',
        description: 'The address may be wrong, or the page has been moved or removed.',
        action: 'Go to the homepage',
    },
} as const satisfies Record<string, SharePage>;

export type SharePageKey = keyof typeof SHARE_PAGES;

export function sharePage(key: SharePageKey): SharePage {
    return SHARE_PAGES[key];
}

/** Pages of events and Brand Spaces. They have no image while these are switched off. */
const LISTING_PAGES: readonly string[] = [
    'events',
    'event',
    'brand-spaces',
    'brand-space',
    'account-events',
    'hosting',
    'new-event',
    'edit-event',
    'your-brand-spaces',
    'new-brand-space',
    'edit-brand-space',
] satisfies SharePageKey[];

export function isSharePageKey(value: string): value is SharePageKey {
    return Object.hasOwn(SHARE_PAGES, value) && (EVENTS_AND_BRAND_SPACES_ENABLED || !LISTING_PAGES.includes(value));
}
