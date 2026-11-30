import { afterEach, describe, expect, it, vi } from 'vitest';

import { base64UrlToBytes, bytesToBase64Url, getPasskeyAssertion } from '@/app/login/_lib/webauthn';

function bytes(...values: number[]): ArrayBuffer {
    return new Uint8Array(values).buffer;
}

describe('webauthn helpers', () => {
    afterEach(() => {
        vi.unstubAllGlobals();
    });

    it('round-trips unpadded base64url with URL-safe characters', () => {
        const encoded = bytesToBase64Url(bytes(251, 255, 254, 1));

        expect(encoded).toBe('-__-AQ');
        expect(Array.from(base64UrlToBytes(encoded))).toEqual([251, 255, 254, 1]);
    });

    it('decodes the challenge for the browser and serialises the assertion for the server', async () => {
        const get = vi.fn().mockResolvedValue({
            id: 'AQID',
            rawId: bytes(1, 2, 3),
            type: 'public-key',
            authenticatorAttachment: 'platform',
            getClientExtensionResults: () => ({}),
            response: {
                clientDataJSON: bytes(4, 5),
                authenticatorData: bytes(6),
                signature: bytes(7, 8, 9),
                userHandle: null,
            },
        });

        vi.stubGlobal('navigator', { credentials: { get } });

        const assertion = await getPasskeyAssertion({ challenge: 'AQID', rpId: 'localhost', userVerification: 'preferred' });
        const publicKey = get.mock.calls[0][0].publicKey;

        expect(Array.from(publicKey.challenge as Uint8Array)).toEqual([1, 2, 3]);
        expect(publicKey).toMatchObject({ rpId: 'localhost', userVerification: 'preferred', allowCredentials: [] });
        expect(assertion).toEqual({
            id: 'AQID',
            rawId: 'AQID',
            type: 'public-key',
            authenticatorAttachment: 'platform',
            clientExtensionResults: {},
            response: {
                clientDataJSON: 'BAU',
                authenticatorData: 'Bg',
                signature: 'BwgJ',
                userHandle: undefined,
            },
        });
    });

    it('fails when the browser returns no credential', async () => {
        vi.stubGlobal('navigator', { credentials: { get: vi.fn().mockResolvedValue(null) } });

        await expect(getPasskeyAssertion({ challenge: 'AQID' })).rejects.toThrow('No passkey was returned.');
    });
});
