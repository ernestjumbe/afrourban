'use client';

import { ImageUploadField, type ImageRemoveResult, type ImageUploadResult } from '@/components/account';
import { IMAGE_ACCEPT, MAX_IMAGE_BYTES, validateImageFile } from '@/lib/forms/image-file';

type ImageActions = {
    url: string | null;
    upload: (formData: FormData) => Promise<ImageUploadResult>;
    remove: () => Promise<ImageRemoveResult>;
};

type OrganizationImagesProps = {
    logo: ImageActions;
    cover: ImageActions;
};

/**
 * Logo + cover upload fields.
 *
 * `'use client'` boundary: passes the client-side `validateImageFile` check to
 * `ImageUploadField`, which a Server Component cannot hand over as a prop.
 * The upload/remove props are Server Actions bound to the organization id.
 */
export function OrganizationImages({ logo, cover }: OrganizationImagesProps) {
    return (
        <div className="grid gap-10">
            <ImageUploadField
                label="Logo"
                name="logo"
                shape="square"
                currentUrl={logo.url}
                uploadAction={logo.upload}
                removeAction={logo.remove}
                accept={IMAGE_ACCEPT}
                maxBytes={MAX_IMAGE_BYTES}
                validate={validateImageFile}
            />
            <ImageUploadField
                label="Cover image"
                name="cover_image"
                shape="banner"
                currentUrl={cover.url}
                uploadAction={cover.upload}
                removeAction={cover.remove}
                accept={IMAGE_ACCEPT}
                maxBytes={MAX_IMAGE_BYTES}
                validate={validateImageFile}
            />
        </div>
    );
}
