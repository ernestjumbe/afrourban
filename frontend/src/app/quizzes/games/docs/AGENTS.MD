# Multiplayer quizzes

Up to six signed-in people play the same quiz at the same time. See the [design](../../../../../../docs/features/multiplayer-quiz/design.md) and the [backend rules](../../../../../../backend/apps/quizzes/docs/architecture.md#multiplayer-games).

## Quick reference

- Entrypoints: [the game page](../[code]/page.tsx) (join, lobby, playing and results at one address), [the join page](../../join/page.tsx) (type a code), [sync](../[code]/sync/route.ts), [story image](../[code]/story/route.tsx).
- [actions.ts](../actions.ts): every write. [_lib/schemas.ts](../_lib/schemas.ts): what Django answers.
- [GameRoom](../_components/GameRoom.tsx) picks the part for the phase: `GameLobby`, `GamePlay` or `GameResults`. [JoinGame](../_components/JoinGame.tsx) is for people who are not in the game.
- [InviteFollowers](../_components/InviteFollowers.tsx) in the lobby and [FollowPlayers](../_components/FollowPlayers.tsx) after the game use [member](../../../members/docs/AGENTS.MD) components.
- Tests: `tests/unit/quizzes/game-*.test.*`, `tests/unit/share/story.test.ts`, `tests/e2e/multiplayer-quiz.spec.ts`.

## Rules to keep

- Never have two requests open at once, and never cancel one. Send every action of a running game through `run()`, and anything else, such as the list of followers or a follow, through `load()`.
- Never show who was right before the end. Django does not send it, so do not ask for it.
- Never send a player's name to a font or emoji service. Names in the story image go through `storyName()`.

## Documentation

- [Implementation](implementation.md): syncing, clocks, focus and the story image.
