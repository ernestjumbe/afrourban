export type ButtonVariant = 'primary' | 'secondary' | 'danger';

const buttonVariants: Record<ButtonVariant, string> = {
    primary: 'btn',
    secondary: 'btn btn-line',
    danger: 'btn btn-danger',
};

/** Button classes from `src/app/styles/components.css`. Use one primary button per form. */
export function buttonClassName(variant: ButtonVariant = 'primary'): string {
    return buttonVariants[variant];
}
