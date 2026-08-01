# Anki deck creation rules

This project holds Anki flashcard decks for learning Spanish (as a Polish speaker).
When asked to create or extend a deck, follow these rules.

## File format

- Plain `.txt` file, semicolon-separated fields become the two columns Anki imports (front / back).
- Always start the file with these two header lines:
  ```
  #separator:semicolon
  #html:true
  ```
- Each following line is one card: `front;back`
- `;` is the field separator (per `#separator:semicolon`), so avoid using `;` inside card text.

## File naming

- `MM_DD-topic.txt`, e.g. `07_23-querer-preferir.txt` for a deck on querer/preferir created July 23.
- `MM_DD` is the creation date (zero-padded month and day), `topic` is a kebab-case description of the deck's content (verb name(s), tense, theme, etc).
- Files live flat in the project's root directory alongside existing decks.

## Card content rules

### Conjugation cards
- One card per pronoun per verb: yo, tú, él/ella/usted, nosotros/nosotras, vosotros/vosotras, ellos/ellas/ustedes.
- Front is always the Spanish pronoun **with the verb name in parentheses**, even in single-verb decks: `yo (querer)`, `tú (querer)`, etc. This stays consistent whether the deck covers one verb or several.
- Back is `<b>conjugated form</b> — Example sentence.` — the conjugated form is bolded, followed by an em dash and one natural example sentence using that form.
- Include vosotros/vosotras forms (targeting European Spanish, not just Latin American).

### Idiom / usage / bonus cards
- Not mandatory — only add these when the verb or topic has a genuinely useful idiomatic construction, polite form, or common usage pattern worth teaching (e.g. `quisiera` as the polite conditional of querer, or `preferir X antes que Y`).
- Front is a **Polish description** of the concept/function (not a literal translation), e.g. `forma grzecznościowa "chciałbym" (querer, condicional)`.
- Back follows the same `<b>phrase</b> — Example sentence.` pattern as conjugation cards.

## Language split (important, don't collapse this)

- Conjugation card fronts: **Spanish** (the pronoun itself, e.g. `tú`), not translated to Polish.
- Idiom/usage card fronts: **Polish** description of when/why you'd use the construction.
- Backs are always Spanish, with the target word/phrase bolded and one example sentence after an em dash.
