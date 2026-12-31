/** jsdom has the dialog element but not its methods. Call it in `beforeEach`. */
export function addDialogMethods() {
    HTMLDialogElement.prototype.showModal = function () {
        this.open = true;
    };
    HTMLDialogElement.prototype.close = function () {
        this.open = false;
        this.dispatchEvent(new Event('close'));
    };
}

/** The image fields of a question, as the browser gets them. */
export const questionImage = {
    image_url: '/media/tower.webp',
    image_small_url: '/media/tower-small.webp',
    image_description: 'A tower beside a river',
};
