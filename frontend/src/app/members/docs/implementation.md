# How the member pages work

## Who sees what

- **Signed out:** a login prompt that names nobody, so a shared link has a preview and gives nothing away. The pages are not indexed.
- **Public or followed:** the parts the owner turned on. **Private and not followed:** name, username, picture, "This profile is private." and the follow button.
- **Oneself:** everything, with a line on each part that says whether others see it, and a link to the settings.
- **Saved quizzes:** `SavedQuizzes` shows the first five bookmarked quizzes, above the saved events and only when `follow_state` is `self`. It loads them from `/quizzes/bookmarks/`, at the same time as the events, and does not depend on the events switch.
- **Saved events:** `BookmarkedEvents` shows the first five of each list, only when `follow_state` is `self`. It loads them from `/events/bookmarks/`, not from the member. A failure in either section leaves the rest of the profile as it is.
- **Staff** have no profile page. They can open others', without a follow button, because `follow_state` is `null`.

## Following

`FollowButton` keeps its place and the focus when its words change, and says the result in a status region. Stopping always asks first, because the button only says "Following" and a tap may be a mistake. For a private profile the question adds that following again needs a new request. For oneself it is the word "You". `refreshes` loads the page again, because what a profile shows depends on the follow.

## Lists of people

`PeopleSection` draws requests, followers, following and blocked people on the account pages. After an action the row goes away, so the focus moves to the heading of the list.

`actions.ts` calls `revalidatePath` for the account lists and `/notifications`, but not after following: that would take the row away from under the button.

## Addresses

`parseUsername()` reads the username from the address. It refuses a slash and names of only dots, which would lead to another path of the API. `memberPath()` escapes the rest.

## Styles

`styles/members.css`. The sections have a `scroll-margin-top` so that the header does not cover them at `/account/privacy#blocked`.
