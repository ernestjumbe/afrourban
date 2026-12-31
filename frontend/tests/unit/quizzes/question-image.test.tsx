import { act, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';

import { QuestionImage } from '@/app/quizzes/_components/QuestionImage';

import { addDialogMethods, questionImage } from './dialog';

beforeEach(addDialogMethods);
afterEach(() => {
    vi.restoreAllMocks();
});

const open = () => {
    fireEvent.click(screen.getByRole('button', { name: 'Enlarge image' }));

    return within(screen.getByRole('dialog', { name: 'Enlarged image' }));
};

/** Say how wide the file is and how wide it is shown, and that it has loaded. */
function load(image: HTMLElement, natural: number, shown: number) {
    vi.spyOn(image as HTMLImageElement, 'naturalWidth', 'get').mockReturnValue(natural);
    vi.spyOn(image, 'clientWidth', 'get').mockReturnValue(shown);
    fireEvent.load(image);
}

it.each([{}, { image_url: null, image_small_url: null, image_description: null }])('is nothing without an image', (question) => {
    const { container } = render(<QuestionImage question={question} credit="Photo: Ama" />);
    expect(container).toBeEmptyDOMElement();
});

it('describes the image and offers the small file', () => {
    render(<QuestionImage question={questionImage} />);
    const image = screen.getByRole('img', { name: 'A tower beside a river' });
    expect(image).toHaveAttribute('src', '/media/tower-small.webp');
    // With a choice of files the browser would stretch small images.
    expect(image).not.toHaveAttribute('srcset');
    expect(image).toHaveAttribute('loading', 'eager');
    // Inside a form it must not send anything.
    expect(screen.getByRole('button')).toHaveAttribute('type', 'button');
});

it('waits with loading when asked to', () => {
    render(<QuestionImage question={questionImage} isLazy />);
    expect(screen.getByRole('img')).toHaveAttribute('loading', 'lazy');
});

it('shows a credit only when it gets one', () => {
    const { rerender } = render(<QuestionImage question={questionImage} />);
    expect(screen.queryByText('Photo: Ama')).not.toBeInTheDocument();
    rerender(<QuestionImage question={questionImage} credit="Photo: Ama" />);
    expect(screen.getByText('Photo: Ama')).toBeInTheDocument();
});

it('opens the large file, zooms both ways and closes', () => {
    render(<QuestionImage question={questionImage} />);
    const dialog = open();
    const large = dialog.getByRole('img', { name: 'A tower beside a river' });
    expect(large).toHaveAttribute('src', '/media/tower.webp');
    expect(dialog.queryByRole('button', { name: 'Zoom in' })).not.toBeInTheDocument();

    load(large, 1920, 390);
    const area = dialog.getByRole('region');
    fireEvent.click(dialog.getByRole('button', { name: 'Zoom in' }));
    expect(area).toHaveClass('is-zoomed');
    fireEvent.click(dialog.getByRole('button', { name: 'Fit to screen' }));
    expect(area).not.toHaveClass('is-zoomed');

    fireEvent.click(dialog.getByRole('button', { name: 'Close' }));
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
});

it('uses the large file when there is no small one', () => {
    render(<QuestionImage question={{ ...questionImage, image_small_url: null }} />);
    expect(screen.getByRole('img')).toHaveAttribute('src', '/media/tower.webp');
});

it.each([
    [120, 120, 0],
    [960, 480, 1],
])('an image of %i pixels shown at %i has %i buttons to enlarge it', (natural, shown, buttons) => {
    render(<QuestionImage question={questionImage} />);
    const image = screen.getByRole('img');
    vi.spyOn(image as HTMLImageElement, 'complete', 'get').mockReturnValue(true);
    load(image, natural, shown);
    expect(screen.queryAllByRole('button', { name: 'Enlarge image' })).toHaveLength(buttons);
    expect(screen.getByRole('img', { name: 'A tower beside a river' })).toBeInTheDocument();
});

it('offers no zoom for an image that already shows every pixel', () => {
    render(<QuestionImage question={questionImage} />);
    const dialog = open();
    load(dialog.getByRole('img'), 300, 300);
    expect(dialog.queryByRole('button', { name: 'Zoom in' })).not.toBeInTheDocument();
});

it('shows the seconds left in the larger view, and only while a clock runs', () => {
    vi.useFakeTimers();
    const { unmount } = render(<QuestionImage question={questionImage} clock={{ endsAt: Date.now() + 12_000, limit: 25 }} />);
    const timer = open().getByRole('timer');
    expect(timer).toHaveTextContent('12 seconds left');
    act(() => vi.advanceTimersByTime(8_000));
    expect(timer).toHaveTextContent('4 seconds left');
    expect(timer).toHaveClass('is-low');
    unmount();
    vi.useRealTimers();

    render(<QuestionImage question={questionImage} />);
    expect(open().queryByRole('timer')).not.toBeInTheDocument();
});
