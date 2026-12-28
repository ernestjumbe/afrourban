import { ImageUploadField, type ImageRemoveResult, type ImageUploadResult } from '@/components/account';

type ImageActions = {
    url: string | null;
    upload: (uploadId: string) => Promise<ImageUploadResult>;
    remove: () => Promise<ImageRemoveResult>;
};

type OrganizationImagesProps = {
    logo: ImageActions;
    cover: ImageActions;
};

/** Logo and cover upload fields. The upload and remove props are Server Actions bound to the organization. */
export function OrganizationImages({ logo, cover }: OrganizationImagesProps) {
    return (
        <div className="grid gap-10">
            <ImageUploadField
                label="Logo"
                kind="organization_logo"
                shape="square"
                currentUrl={logo.url}
                uploadAction={logo.upload}
                removeAction={logo.remove}
            />
            <ImageUploadField
                label="Cover image"
                kind="organization_cover"
                shape="banner"
                currentUrl={cover.url}
                uploadAction={cover.upload}
                removeAction={cover.remove}
            />
        </div>
    );
}
