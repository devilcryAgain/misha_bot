import logging

from gigachat import GigaChat
from gigachat.models import Chat, Messages, MessagesRole

from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup,
    ReplyKeyboardMarkup, KeyboardButton, BotCommand, MenuButtonCommands,
)
from telegram.ext import (
    Application, CommandHandler, MessageHandler, CallbackQueryHandler,
    filters, ContextTypes,
)

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# ========== 配置区域 ==========
TOKEN = "9284766898:AAHydkJ4Fu74CBavAV7Qv1OLMtcKYjiy11M"  # 建议改用环境变量

GIGACHAT_CREDENTIALS = "MDFhMGE1NmYtNGE0ZS03YmUxLTg1MDgtYTExMmRjYmZkMDkwOjdhOGU2MjczLTM3NmMtNDZlZC1hY2JmLWE3N2ZkYzI3ZmFkNQ=="

giga_client = GigaChat(
    credentials=GIGACHAT_CREDENTIALS,
    scope="GIGACHAT_API_PERS",
    model="GigaChat-2",
    verify_ssl_certs=False,
)

SUBJECTS = {
    "russian": "Русский язык",
    "math": "Математика",
    "geometry": "Геометрия",
    "physics": "Физика",
    "algebra": "Алгебра",
}

SUBJECT_BUTTONS = {
    "📚 Русский язык": "russian",
    "➗ Математика": "math",
    "📐 Геометрия": "geometry",
    "⚛ Физика": "physics",
    "🔢 Алгебра": "algebra",
}

GRADES = ["6", "7", "8", "9"]

# Кнопки управления
BTN_START = "🚀 Старт"
BTN_STOP = "🛑 Стоп"


# ---------- Клавиатуры ----------

def main_reply_keyboard() -> ReplyKeyboardMarkup:
    """Постоянная клавиатура: Старт/Стоп + предметы."""
    subject_items = list(SUBJECT_BUTTONS)
    rows = [subject_items[i:i + 2] for i in range(0, len(subject_items), 2)]
    rows.append([KeyboardButton(BTN_START), KeyboardButton(BTN_STOP)])
    return ReplyKeyboardMarkup(
        [[KeyboardButton(t) for t in row] for row in rows],
        resize_keyboard=True,
        is_persistent=True,
        input_field_placeholder="Выбери предмет или нажми Старт/Стоп..."
    )


def control_inline_keyboard() -> InlineKeyboardMarkup:
    """Inline-кнопки Старт/Стоп для меню."""
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🚀 Старт", callback_data="control:start"),
            InlineKeyboardButton("🛑 Стоп", callback_data="control:stop"),
        ],
    ])


def grades_inline_keyboard(subject_key: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(f"{g} класс", callback_data=f"grade:{subject_key}:{g}")
         for g in GRADES],
        [
            InlineKeyboardButton("⬅ Назад", callback_data="back:subjects"),
            InlineKeyboardButton("🛑 Стоп", callback_data="control:stop"),
        ],
    ])


def actions_inline_keyboard(subject_key: str, grade: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("✏️ Решить задачу", callback_data=f"solve:{subject_key}:{grade}")],
        [InlineKeyboardButton("📖 Узнать теорию", callback_data=f"learn:{subject_key}:{grade}")],
        [InlineKeyboardButton("📝 Примеры заданий", callback_data=f"examples:{subject_key}:{grade}")],
        [
            InlineKeyboardButton("🔄 Сменить предмет/класс", callback_data="back:subjects"),
            InlineKeyboardButton("🛑 Стоп", callback_data="control:stop"),
        ],
    ])


def stopped_inline_keyboard() -> InlineKeyboardMarkup:
    """Кнопка, которая показывается, когда бот остановлен."""
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🚀 Запустить бота", callback_data="control:start")],
    ])


# ---------- GigaChat ----------

async def ask_gigachat(subject_name: str, grade: str, task_text: str) -> str:
    prompt = (
        f"Ты — помощник по учёбе. Предмет: {subject_name}, класс: {grade}.\n"
        f"Реши следующую задачу и объясни решение по шагам:\n\n{task_text}"
    )
    try:
        chat = Chat(
            messages=[Messages(role=MessagesRole.USER, content=prompt)]
        )
        response = giga_client.chat(chat)
        answer = response.choices[0].message.content
        return answer if answer else "❌ Модель вернула пустой ответ."
    except Exception as e:
        logger.error("GigaChat API error: %s", e)
        return "❌ Не удалось получить ответ от GigaChat. Попробуйте позже."


# ---------- Вспомогательные ----------

def is_running(context: ContextTypes.DEFAULT_TYPE) -> bool:
    """По умолчанию бот считается запущенным."""
    return context.user_data.get("running", True)


# ---------- Обработчики ----------

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    context.user_data["running"] = True
    await update.message.reply_text(
        "Привет! Я чат-бот *Reshatel*.\n"
        "Выбери предмет кнопками ниже или управляй ботом через кнопки *Старт* / *Стоп*.",
        parse_mode="Markdown",
        reply_markup=main_reply_keyboard()
    )
    await update.message.reply_text(
        "Управление ботом:",
        reply_markup=control_inline_keyboard()
    )


async def stop_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    context.user_data["running"] = False
    context.user_data["awaiting_task"] = False
    await update.message.reply_text(
        "🛑 *Бот остановлен.*\n\n"
        "Пока бот не работает, он не будет отвечать на сообщения.\n"
        "Нажми *🚀 Старт* или отправь /start, чтобы возобновить.",
        parse_mode="Markdown",
        reply_markup=stopped_inline_keyboard()
    )


async def resume_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    context.user_data["running"] = True
    await update.message.reply_text(
        "✅ *Бот снова работает!*\nВыбери предмет:",
        parse_mode="Markdown",
        reply_markup=main_reply_keyboard()
    )


async def handle_subject_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_running(context):
        await update.message.reply_text(
            "🛑 Бот остановлен. Нажми *🚀 Старт*, чтобы запустить.",
            parse_mode="Markdown",
            reply_markup=stopped_inline_keyboard()
        )
        return

    text = update.message.text

    # Кнопки Старт / Стоп
    if text == BTN_START:
        await resume_command(update, context)
        return
    if text == BTN_STOP:
        await stop_command(update, context)
        return

    key = SUBJECT_BUTTONS.get(text)
    if not key:
        return
    await update.message.reply_text(
        f"Предмет: *{SUBJECTS[key]}*\nВыбери класс:",
        parse_mode="Markdown",
        reply_markup=grades_inline_keyboard(key)
    )


async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    await q.answer()
    data = q.data

    # --- Управление Старт/Стоп ---
    if data == "control:start":
        context.user_data["running"] = True
        try:
            await q.edit_message_text(
                "✅ *Бот запущен!*\nВыбери предмет кнопками ниже.",
                parse_mode="Markdown",
                reply_markup=control_inline_keyboard()
            )
        except Exception:
            await q.message.reply_text(
                "✅ *Бот запущен!*\nВыбери предмет кнопками ниже.",
                parse_mode="Markdown",
                reply_markup=main_reply_keyboard()
            )
        return

    if data == "control:stop":
        context.user_data["running"] = False
        context.user_data["awaiting_task"] = False
        try:
            await q.edit_message_text(
                "🛑 *Бот остановлен.*\n\n"
                "Нажми *🚀 Запустить бота*, чтобы возобновить работу.",
                parse_mode="Markdown",
                reply_markup=stopped_inline_keyboard()
            )
        except Exception:
            await q.message.reply_text(
                "🛑 *Бот остановлен.*",
                parse_mode="Markdown",
                reply_markup=stopped_inline_keyboard()
            )
        return

    # --- Всё остальное работает только когда бот запущен ---
    if not is_running(context):
        await q.message.reply_text(
            "🛑 Бот остановлен. Нажми *🚀 Запустить бота*, чтобы продолжить.",
            parse_mode="Markdown",
            reply_markup=stopped_inline_keyboard()
        )
        return

    if data == "back:subjects":
        await q.edit_message_text(
            "Выбери предмет заново (кнопки внизу).",
            reply_markup=control_inline_keyboard()
        )
        return

    if data.startswith("grade:"):
        _, subject_key, grade = data.split(":", 2)
        subject_name = SUBJECTS[subject_key]

        context.user_data["subject"] = subject_key
        context.user_data["grade"] = grade

        await q.edit_message_text(
            f"✅ *{subject_name}*, *{grade} класс*\n\n"
            f"Здравствуйте! Я чат-бот *Reshatel*.\n"
            f"Что нужно решить или узнать?",
            parse_mode="Markdown",
            reply_markup=actions_inline_keyboard(subject_key, grade)
        )
        return

    if data.startswith("solve:"):
        _, subject_key, grade = data.split(":", 2)
        await q.edit_message_text(
            f"✏️ *{SUBJECTS[subject_key]}, {grade} класс*\n\n"
            f"Напишите условие задачи — я помогу с решением.",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([
                [
                    InlineKeyboardButton("⬅ Назад", callback_data=f"grade:{subject_key}:{grade}"),
                    InlineKeyboardButton("🛑 Стоп", callback_data="control:stop"),
                ]
            ])
        )
        context.user_data["awaiting_task"] = True
        return

    if data.startswith("learn:"):
        _, subject_key, grade = data.split(":", 2)
        await q.edit_message_text(
            f"📖 *{SUBJECTS[subject_key]}, {grade} класс — теория*\n\n"
            f"Здесь будет список тем и материалы.",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([
                [
                    InlineKeyboardButton("⬅ Назад", callback_data=f"grade:{subject_key}:{grade}"),
                    InlineKeyboardButton("🛑 Стоп", callback_data="control:stop"),
                ]
            ])
        )
        return

    if data.startswith("examples:"):
        _, subject_key, grade = data.split(":", 2)
        await q.edit_message_text(
            f"📝 *{SUBJECTS[subject_key]}, {grade} класс — примеры*\n\n"
            f"Здесь будут примеры заданий.",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([
                [
                    InlineKeyboardButton("⬅ Назад", callback_data=f"grade:{subject_key}:{grade}"),
                    InlineKeyboardButton("🛑 Стоп", callback_data="control:stop"),
                ]
            ])
        )
        return


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "/start — 🚀 запустить бота и открыть меню\n"
        "/stop — 🛑 остановить бота\n"
        "/help — эта справка\n\n"
        "Также можно пользоваться кнопками *Старт* / *Стоп* внизу экрана.",
        parse_mode="Markdown"
    )


async def echo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    # Если бот остановлен — игнорируем (или подсказываем)
    if not is_running(context):
        await update.message.reply_text(
            "🛑 Бот остановлен. Нажми *🚀 Старт*, чтобы запустить.",
            parse_mode="Markdown",
            reply_markup=stopped_inline_keyboard()
        )
        return

    # Обработка кнопок Старт/Стоп из reply-клавиатуры
    text = update.message.text
    if text == BTN_START:
        await resume_command(update, context)
        return
    if text == BTN_STOP:
        await stop_command(update, context)
        return

    # Режим ожидания задачи
    if context.user_data.get("awaiting_task"):
        context.user_data["awaiting_task"] = False

        subject_key = context.user_data.get("subject", "")
        grade = context.user_data.get("grade", "")
        subject_name = SUBJECTS.get(subject_key, "—")
        task_text = update.message.text

        wait_msg = await update.message.reply_text(
            f"🤔 Думаю над задачей по предмету *{subject_name}*, *{grade} класс*...",
            parse_mode="Markdown"
        )

        answer = await ask_gigachat(subject_name, grade, task_text)

        if len(answer) <= 4000:
            await wait_msg.edit_text(answer)
        else:
            await wait_msg.edit_text(answer[:4000] + "\n\n... (ответ обрезан)")
        return

    await update.message.reply_text(
        f"Вы написали: {update.message.text}\n"
        f"Чтобы открыть меню, введите /start\n"
        f"Управление: кнопки 🚀 Старт / 🛑 Стоп."
    )


async def post_init(app: Application) -> None:
    await app.bot.set_my_commands([
        BotCommand("start", "🚀 Запустить бота / открыть меню"),
        BotCommand("stop", "🛑 Остановить бота"),
        BotCommand("help", "❓ Помощь"),
    ])
    await app.bot.set_chat_menu_button(menu_button=MenuButtonCommands())


def main() -> None:
    app = Application.builder().token(TOKEN).post_init(post_init).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("stop", stop_command))
    app.add_handler(CommandHandler("help", help_command))

    # Предметы (только когда бот запущен — внутри хендлера проверка)
    pattern = "^(" + "|".join(s.replace("|", r"\|") for s in SUBJECT_BUTTONS) + "|" + BTN_START + "|" + BTN_STOP + ")$"
    app.add_handler(MessageHandler(
        filters.TEXT & ~filters.COMMAND & filters.Regex(pattern),
        handle_subject_text
    ))

    app.add_handler(CallbackQueryHandler(handle_callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, echo))

    app.run_polling()


if __name__ == "__main__":
    main()
