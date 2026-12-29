export {};

type ConsentType = {
    id: string;
    label: string;
    /** HTML */
    description: string;
    required?: boolean;
    defaultValue?: boolean;
    gtag?: string | string[];
    onAccept?: () => void;
    onReject?: () => void;
};

type ConsentConfig = {
    consentTypes: ConsentType[];
    onPromptOpen?: () => void;
    text?: {
        prompt?: {
            accessibleLabel?: string;
            /** HTML */
            description?: string;
            acceptAllButtonText?: string;
            rejectNonEssentialButtonText?: string;
            preferencesButtonText?: string;
        };
        preferences?: {
            title?: string;
            /** HTML */
            description?: string;
            saveButtonText?: string;
            creditLinkText?: string;
        };
    };
};

declare global {
    interface Window {
        /** Only the parts we use. */
        silktideConsentManager?: {
            init(config: ConsentConfig): void;
            getInstance(): { toggleModal(show: boolean): void } | undefined;
        };
    }
}
