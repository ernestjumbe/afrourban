/**
 * Browser-side WebAuthn assertion helper. Converts the JSON options issued by
 * Django into the binary form `navigator.credentials.get()` needs, and the
 * resulting assertion back into JSON for the server.
 */

type CredentialDescriptorJSON = {
    id: string;
    type: 'public-key';
    transports?: AuthenticatorTransport[];
};

export type PasskeyRequestOptionsJSON = {
    challenge: string;
    timeout?: number;
    rpId?: string;
    allowCredentials?: CredentialDescriptorJSON[];
    userVerification?: UserVerificationRequirement;
};

export type PasskeyAssertionJSON = {
    id: string;
    rawId: string;
    type: string;
    authenticatorAttachment?: string;
    clientExtensionResults: AuthenticationExtensionsClientOutputs;
    response: {
        clientDataJSON: string;
        authenticatorData: string;
        signature: string;
        userHandle?: string;
    };
};

export function base64UrlToBytes(value: string): Uint8Array<ArrayBuffer> {
    const base64 = value.replace(/-/g, '+').replace(/_/g, '/');
    const binary = atob(base64.padEnd(Math.ceil(base64.length / 4) * 4, '='));
    const bytes = new Uint8Array(new ArrayBuffer(binary.length));

    for (let index = 0; index < binary.length; index += 1) {
        bytes[index] = binary.charCodeAt(index);
    }

    return bytes;
}

export function bytesToBase64Url(buffer: ArrayBuffer): string {
    let binary = '';

    for (const byte of new Uint8Array(buffer)) {
        binary += String.fromCharCode(byte);
    }

    return btoa(binary).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}

export function isWebAuthnSupported(): boolean {
    return typeof window !== 'undefined' && typeof window.PublicKeyCredential !== 'undefined' && Boolean(navigator.credentials);
}

export async function getPasskeyAssertion(options: PasskeyRequestOptionsJSON): Promise<PasskeyAssertionJSON> {
    const credential = (await navigator.credentials.get({
        publicKey: {
            challenge: base64UrlToBytes(options.challenge),
            timeout: options.timeout,
            rpId: options.rpId,
            userVerification: options.userVerification,
            allowCredentials: (options.allowCredentials ?? []).map((descriptor) => ({
                id: base64UrlToBytes(descriptor.id),
                type: descriptor.type,
                transports: descriptor.transports,
            })),
        },
    })) as PublicKeyCredential | null;

    if (!credential) {
        throw new Error('No passkey was returned.');
    }

    const response = credential.response as AuthenticatorAssertionResponse;

    return {
        id: credential.id,
        rawId: bytesToBase64Url(credential.rawId),
        type: credential.type,
        authenticatorAttachment: credential.authenticatorAttachment ?? undefined,
        clientExtensionResults: credential.getClientExtensionResults(),
        response: {
            clientDataJSON: bytesToBase64Url(response.clientDataJSON),
            authenticatorData: bytesToBase64Url(response.authenticatorData),
            signature: bytesToBase64Url(response.signature),
            userHandle: response.userHandle ? bytesToBase64Url(response.userHandle) : undefined,
        },
    };
}
