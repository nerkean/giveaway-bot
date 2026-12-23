"""Тексты новых возможностей: игры, эфир, партнёры, подарки, оформление. Вливаются в общий словарь bot/i18n.py."""

MORE: dict[str, dict[str, str]] = {
    # ------------------------------------------------------------ викторина, число, конкурс
    "play.bad_question": {
        "ru": "Проверь вопрос: он и все варианты должны быть заполнены, а верный ответ отмечен.",
        "en": "Check the question: fill in every option and mark the right one."},
    "play.same_options": {"ru": "Варианты ответа не должны повторяться.", "en": "The answers must differ from each other."},
    "play.bad_number": {
        "ru": "Проверь числа: ответ должен быть внутри диапазона, а в диапазоне — хотя бы три числа.",
        "en": "Check the numbers: the answer must be inside the range, and the range needs at least three numbers."},
    "play.contest_golden": {"ru": "Конкурс с голосованием входит в «Золотые чернила».", "en": "Contests with voting come with Golden Ink."},
    "play.quiz_golden": {
        "ru": "Один вопрос бесплатно, до трёх — в «Золотых чернилах».", "en": "One question is free, up to three come with Golden Ink."},
    "play.number_once": {
        "ru": "«Угадай число» нельзя повторять по расписанию: ответ после первого раза все уже знают.",
        "en": "A guessing game can't repeat on schedule: everyone knows the answer after the first time."},
    "play.guess_range": {"ru": "Впиши целое число из диапазона.", "en": "Enter a whole number within the range."},
    "play.work_length": {"ru": "Напиши от 2 до 280 символов.", "en": "Write 2 to 280 characters."},
    "play.work_links": {"ru": "Без ссылок и @имён: это конкурс, а не реклама.", "en": "No links or @names: it's a contest, not an ad."},
    "play.work_locked": {
        "ru": "За эту работу уже голосуют, поэтому менять её нельзя.", "en": "People are already voting for this entry, so it can't be changed."},
    "play.quiz_first": {"ru": "Сначала ответь на вопросы.", "en": "Answer the questions first."},
    "play.quiz_out": {
        "ru": "Попытки закончились, поэтому участвовать не получится. Бывает! В другой раз повезёт.",
        "en": "You're out of attempts, so you can't join this one. It happens! Better luck next time."},
    "play.vote_self": {"ru": "За себя голосовать нельзя, даже если работа лучшая.", "en": "You can't vote for yourself, even if yours is the best."},
    "play.vote_spent": {"ru": "Все голоса потрачены. Забери один, чтобы отдать другому.", "en": "You're out of votes. Take one back to give it to someone else."},
    "play.vote_twin": {"ru": "С этого устройства уже голосовали с другого аккаунта.", "en": "Someone has already voted from this device with another account."},
    "play.no_work": {"ru": "Этой работы больше нет.", "en": "This entry is gone."},
    "play.flagged": {"ru": "Спасибо! Передала организатору.", "en": "Thanks! I've told the organizer."},
    "play.answered": {"ru": "ответ {guess}", "en": "answered {guess}"},
    "play.voted": {"ru": "«{work}», голосов: {votes}", "en": "“{work}”, votes: {votes}"},
    "post.quiz": {"ru": "❓ <b>Вопрос на входе:</b> {question}", "en": "❓ <b>Question to join:</b> {question}"},
    "post.quiz_many": {"ru": "❓ <b>На входе викторина:</b> вопросов — {count}", "en": "❓ <b>Quiz to join:</b> {count} questions"},
    "post.number": {
        "ru": "🔢 <b>Угадай число от {low} до {high}</b>\n{question}\nПобедит самый близкий ответ.",
        "en": "🔢 <b>Guess the number from {low} to {high}</b>\n{question}\nThe closest answer wins."},
    "post.contest": {
        "ru": "✍️ <b>Конкурс:</b> {question}\nПобедителей выберут голосованием.",
        "en": "✍️ <b>Contest:</b> {question}\nThe winners are chosen by vote."},
    "results.answer": {"ru": "🔢 Правильный ответ: <b>{answer}</b>", "en": "🔢 The right answer: <b>{answer}</b>"},
}
