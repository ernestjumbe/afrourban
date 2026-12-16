import { z } from 'zod';

import { logRuntimeConfigLoaded, logStartupFailure } from './logging';

const DEV_PORT_MIN = 3030;
const DEV_PORT_MAX = 4000;

/*
 * Any valid TCP port parses here; the 3030-4000 range is enforced below for
 * development and test only. In production the container listens on 3000 behind
 * the gateway, and the public SITE_URL (https, no port) never matches it.
 */
const portSchema = z.preprocess(
    (value) => (value === undefined || value === '' ? DEV_PORT_MIN : value),
    z.coerce.number().int().min(1).max(65535),
);

const booleanSchema = z.preprocess((value) => {
    if (typeof value === 'string') {
        return value.toLowerCase() === 'true';
    }

    return value;
}, z.boolean());

const runtimeConfigSchema = z
    .object({
        FRONTEND_PORT: portSchema,
        NODE_ENV: z.enum(['development', 'test', 'production']),
        SITE_URL: z.string().url(),
        API_URL: z.string().url().optional(),
        AUTH_SECRET: z.string().min(1).optional(),
        AUTH_TRUST_HOST: booleanSchema.optional(),
    })
    .superRefine((env, context) => {
        if (env.NODE_ENV === 'production') {
            return;
        }

        if (env.FRONTEND_PORT < DEV_PORT_MIN || env.FRONTEND_PORT > DEV_PORT_MAX) {
            context.addIssue({
                code: z.ZodIssueCode.custom,
                message: `FRONTEND_PORT must be between ${DEV_PORT_MIN} and ${DEV_PORT_MAX} outside production.`,
                path: ['FRONTEND_PORT'],
            });

            return;
        }

        const parsedSiteUrl = new URL(env.SITE_URL);
        const sitePort = parsedSiteUrl.port === '' ? 80 : Number(parsedSiteUrl.port);

        if (sitePort !== env.FRONTEND_PORT) {
            context.addIssue({
                code: z.ZodIssueCode.custom,
                message: 'SITE_URL port must match FRONTEND_PORT.',
                path: ['SITE_URL'],
            });
        }
    })
    .transform((env) => ({
        port: env.FRONTEND_PORT,
        nodeEnv: env.NODE_ENV,
        siteUrl: env.SITE_URL,
        apiUrl: env.API_URL,
        authSecret: env.AUTH_SECRET,
        authTrustHost: env.AUTH_TRUST_HOST ?? false,
    }));

export type FrontendRuntimeConfig = z.infer<typeof runtimeConfigSchema>;
export type ReservedServerConfig = Pick<FrontendRuntimeConfig, 'apiUrl' | 'authSecret' | 'authTrustHost'>;

let cachedRuntimeConfig: FrontendRuntimeConfig | null = null;

export function parseRuntimeConfig(env: NodeJS.ProcessEnv): FrontendRuntimeConfig {
    const parsed = runtimeConfigSchema.safeParse(env);

    if (!parsed.success) {
        logStartupFailure(
            parsed.error.issues.map((issue) => ({
                path: issue.path.join('.') || 'root',
                message: issue.message,
            })),
        );

        throw new Error('Invalid frontend runtime configuration.');
    }

    logRuntimeConfigLoaded({
        nodeEnv: parsed.data.nodeEnv,
        port: parsed.data.port,
        siteUrl: parsed.data.siteUrl,
    });

    return parsed.data;
}

export function getRuntimeConfig(): FrontendRuntimeConfig {
    if (cachedRuntimeConfig) {
        return cachedRuntimeConfig;
    }

    cachedRuntimeConfig = parseRuntimeConfig(process.env);

    return cachedRuntimeConfig;
}

export function getReservedServerConfig(): ReservedServerConfig {
    const runtimeConfig = getRuntimeConfig();

    return {
        apiUrl: runtimeConfig.apiUrl,
        authSecret: runtimeConfig.authSecret,
        authTrustHost: runtimeConfig.authTrustHost,
    };
}

export function resetRuntimeConfigForTests(): void {
    cachedRuntimeConfig = null;
}