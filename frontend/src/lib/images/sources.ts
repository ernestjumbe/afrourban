/* Which of the two stored files a page shows. Client and server safe. */

/** The longest side of the small and the large file (`backend/apps/images/kinds.py`). */
const WIDTHS = { cover: [960, 1920], quizChoice: [600, 1200] } as const;

/**
 * `src`, `srcSet` and `sizes` for an `<img>`. An image from before resizing has
 * no small file, and then there is nothing to choose from.
 */
export function imageSources(kind: keyof typeof WIDTHS, large: string, small: string | null | undefined, sizes: string) {
    const [smallWidth, largeWidth] = WIDTHS[kind];

    return small ? { src: large, srcSet: `${small} ${smallWidth}w, ${large} ${largeWidth}w`, sizes } : { src: large };
}
