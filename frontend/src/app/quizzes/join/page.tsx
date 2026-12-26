import { ListIntro, ListSignIn } from '@/components/list-page';
import { readAccessToken } from '@/lib/api/access-token';
import { pageMetadata } from '@/lib/share/metadata';

import { CodeForm } from './_components/CodeForm';

export const metadata = pageMetadata('quiz-join', { robots: { index: false } });

/** `/quizzes/join`: go to a game with the code someone read out. */
export default async function JoinPage() {
    if (!(await readAccessToken())) {
        return <ListSignIn title="Join a game" body="Log in to play a quiz with others." path="/quizzes/join" />;
    }

    return (
        <div className="list-page">
            <ListIntro title="Join a game" body="Type the code you got from the host.">
                <CodeForm />
            </ListIntro>
        </div>
    );
}
