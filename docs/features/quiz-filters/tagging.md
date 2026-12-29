# How to tag a quiz

For staff. You do this in the Django admin, on the page of the quiz. Members use these tags to find quizzes on `/quizzes`, and see them as links under "More like this" on the quiz's page.

## What each part means

| Part | Use it for | Example |
|---|---|---|
| Topic | What the quiz is about. Its colour is the colour of the quiz on the site | Music |
| Period | When the subject took place | Before 1500 |
| Other | Anything else that several quizzes share | Football |
| Countries | The countries that the quiz is about | Ghana |
| Regions | A part of the world, when the quiz is about it as a whole | West Africa |

Topics, periods and other tags are all in the **Tags** field. The kind belongs to the tag, not to the quiz.

## Tag a quiz

1. Choose at least one topic. One or two are enough. With two, the first by name that has a colour gives the quiz its colour.
2. Choose the countries that most of its questions are about.
3. Choose periods only when the quiz is clearly about them.
4. Add other tags only when more quizzes will have them.

You never tag length or difficulty. Length is the number of questions in one round.

## Countries or a region?

- About one, two or three countries: choose the countries. A member who asks for West Africa also finds quizzes about Ghana.
- About a whole region: choose the region, not every country in it. A member who asks for Ghana does **not** find a quiz that only has West Africa, because it may not say anything about Ghana.
- About the whole world, or no place at all: leave both empty.

## "General"

"General" is the topic for general knowledge. A published quiz without a topic gets it by itself, also when you take away its last topic. When you add another topic, remove "General" yourself, unless the quiz is also general knowledge.

"General" cannot be deleted, and it always stays a topic. You can change its name.

## Add or change a tag

Under **Tags**, choose the kind. Only a topic can have a colour, and it may have none. **Position** sets the order of the periods, with the earliest first: leave gaps, such as 10, 20 and 30. A new topic shows in the filter as soon as a published quiz has it.

## Find quizzes that need tags

In the list of quizzes, use the filters on the right:

- **By topic**, "General only": quizzes that nobody gave a topic, and real general knowledge.
- **By topic**, "No topic": should be empty. A quiz can only get here while a new release is being put live. Open it and save it, and it gets "General".
- **By place**, "No place": quizzes without a country or region.

Quizzes from before this feature start with "General" or their old tag, and without a place. Until someone tags them, members do not find them by place or period.
