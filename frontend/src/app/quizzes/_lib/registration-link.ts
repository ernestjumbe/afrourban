/** The address of the sign-up page, saying which question of the day someone came from. */
export function registrationHref(questionId?: number): string {
    return questionId ? `/registration?question=${questionId}` : '/registration';
}
