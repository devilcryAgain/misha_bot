\import logging
import re
from pathlib import Path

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
TOKEN = "9284766898:AAHydkJ4Fu74CBavAV7Qv1OLMtcKYjiy11M"

GIGACHAT_CREDENTIALS = "MDFhMGE1NmYtNGE0ZS03YmUxLTg1MDgtYTExMmRjYmZkMDkwOjdhOGU2MjczLTM3NmMtNDZlZC1hY2JmLWE3N2ZkYzI3ZmFkNQ=="

giga_client = GigaChat(
    credentials=GIGACHAT_CREDENTIALS,
    scope="GIGACHAT_API_PERS",
    model="GigaChat-2",
    verify_ssl_certs=False,
)

# ========== Загрузка правил из RULES.md ==========
RULES_PATH = Path(__file__).parent / "RULES.md"


def load_rules() -> str:
    """Загружает правила из RULES.md. Если файла нет — возвращает базовые правила."""
    try:
        rules = RULES_PATH.read_text(encoding="utf-8").strip()
        logger.info("RULES.md загружен (%d символов)", len(rules))
        return rules
    except FileNotFoundError:
        logger.warning("RULES.md не найден по пути %s — использую правила по умолчанию", RULES_PATH)
        return (
            "Отвечай только в рамках выбранного предмета. "
            "Используй только чистый текст без Markdown, без LaTeX и без знака доллара."
        )
    except Exception as e:
        logger.error("Ошибка чтения RULES.md: %s", e)
        return (
            "Отвечай только в рамках выбранного предмета. "
            "Используй только чистый текст без Markdown, без LaTeX и без знака доллара."
        )


RULES_TEXT = load_rules()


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

BTN_START = "🚀 Старт"
BTN_STOP = "🛑 Стоп"


# ---------- Клавиатуры ----------

def main_reply_keyboard() -> ReplyKeyboardMarkup:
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
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🚀 Запустить бота", callback_data="control:start")],
    ])


# ---------- Очистка Markdown и LaTeX ----------

def strip_markdown(text: str) -> str:
    """Убирает Markdown-разметку, LaTeX и знаки доллара, оставляя чистый текст."""
    if not text:
        return text

    # --- LaTeX-разметка ---
    text = re.sub(r"\\\[(.*?)\\\]", r"\1", text, flags=re.DOTALL)
    text = re.sub(r"\\\((.*?)\\\)", r"\1", text, flags=re.DOTALL)
    text = re.sub(r"\$\$(.*?)\$\$", r"\1", text, flags=re.DOTALL)
    text = re.sub(r"\$([^$\n]+?)\$", r"\1", text)
    text = text.replace("$", "")

    # --- Типичные LaTeX-команды ---
    text = re.sub(r"\\frac\{([^{}]+)\}\{([^{}]+)\}", r"\1/\2", text)
    text = re.sub(r"\\sqrt\{([^{}]+)\}", r"корень из \1", text)
    text = text.replace("\\cdot", "*").replace("\\times", "*")
    text = text.replace("\\le", "<=").replace("\\leq", "<=")
    text = text.replace("\\ge", ">=").replace("\\geq", ">=")
    text = text.replace("\\ne", "!=").replace("\\neq", "!=")
    text = text.replace("\\pi", "пи")
    text = re.sub(r"\\[a-zA-Z]+\{([^{}]*)\}", r"\1", text)
    text = re.sub(r"\\[a-zA-Z]+", "", text)

    # --- Markdown ---
    text = re.sub(r"```.*?```", "", text, flags=re.DOTALL)
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = re.sub(r"^#{1,6}\s*", "", text, flags=re.MULTILINE)
    text = re.sub(r"\*\*(.*?)\*\*", r"\1", text)
    text = re.sub(r"__(.*?)__", r"\1", text)
    text = re.sub(r"\*(.*?)\*", r"\1", text)
    text = re.sub(r"_(.*?)_", r"\1", text)
    text = re.sub(r"^\s*[-*+]\s+", "", text, flags=re.MULTILINE)
    text = re.sub(r"^\s*>\s?", "", text, flags=re.MULTILINE)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"^\s*-{3,}\s*$", "", text, flags=re.MULTILINE)
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


# ---------- GigaChat ----------

async def ask_gigachat(subject_name: str, grade: str, task_text: str) -> str:
    """Отправляет задачу в GigaChat с правилами из RULES.md и чистит ответ."""
    system_prompt = (
        f"Ты — помощник по учёбе. Предмет: {subject_name}, класс: {grade}.\n\n"
        f"Строго соблюдай следующие правила:\n\n{RULES_TEXT}\n\n"
        f"Особое напоминание: НИКОГДА не используй знак доллара ($) и LaTeX. "
        f"Числа и формулы пиши обычным текстом, например: x = 3, 2 + 2 = 4, 1/2."
    )

    user_prompt = f"Реши задачу и объясни решение по шагам.\n\n{task_text}"

    try:
        chat = Chat(
            messages=[
                Messages(role=MessagesRole.SYSTEM, content=system_prompt),
                Messages(role=MessagesRole.USER, content=user_prompt),
            ]
        )
        response = giga_client.chat(chat)
        answer = response.choices[0].message.content
        if not answer:
            return "Модель вернула пустой ответ."
        return strip_markdown(answer)
    except Exception as e:
        logger.error("GigaChat API error: %s", e)
        return "Не удалось получить ответ от GigaChat. Попробуйте позже."


# ---------- Вспомогательные ----------

def is_running(context: ContextTypes.DEFAULT_TYPE) -> bool:
    return context.user_data.get("running", True)


# ---------- Обработчики ----------

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    context.user_data["running"] = True
    await update.message.reply_text(
        "Привет! Я чат-бот Reshatel.\n"
        "Выбери предмет кнопками ниже или управляй ботом через кнопки Старт / Стоп.",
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
        "🛑 Бот остановлен.\n\n"
        "Пока бот не работает, он не будет отвечать на сообщения.\n"
        "Нажми 🚀 Старт или отправь /start, чтобы возобновить.",
        reply_markup=stopped_inline_keyboard()
    )


async def resume_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    context.user_data["running"] = True
    await update.message.reply_text(
        "✅ Бот снова работает!\nВыбери предмет:",
        reply_markup=main_reply_keyboard()
    )


async def handle_subject_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_running(context):
        await update.message.reply_text(
            "🛑 Бот остановлен. Нажми 🚀 Старт, чтобы запустить.",
            reply_markup=stopped_inline_keyboard()
        )
        return

    text = update.message.text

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
        f"Предмет: {SUBJECTS[key]}\nВыбери класс:",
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
                "✅ Бот запущен!\nВыбери предмет кнопками ниже.",
                reply_markup=control_inline_keyboard()
            )
        except Exception:
            await q.message.reply_text(
                "✅ Бот запущен!\nВыбери предмет кнопками ниже.",
                reply_markup=main_reply_keyboard()
            )
        return

    if data == "control:stop":
        context.user_data["running"] = False
        context.user_data["awaiting_task"] = False
        try:
            await q.edit_message_text(
                "🛑 Бот остановлен.\n\nНажми 🚀 Запустить бота, чтобы возобновить работу.",
                reply_markup=stopped_inline_keyboard()
            )
        except Exception:
            await q.message.reply_text(
                "🛑 Бот остановлен.",
                reply_markup=stopped_inline_keyboard()
            )
        return

    # --- Всё остальное только если бот запущен ---
    if not is_running(context):
        await q.message.reply_text(
            "🛑 Бот остановлен. Нажми 🚀 Запустить бота, чтобы продолжить.",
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
            f"✅ {subject_name}, {grade} класс\n\n"
            f"Здравствуйте! Я чат-бот Reshatel.\n"
            f"Что нужно решить или узнать?",
            reply_markup=actions_inline_keyboard(subject_key, grade)
        )
        return

    if data.startswith("solve:"):
        _, subject_key, grade = data.split(":", 2)
        await q.edit_message_text(
            f"✏️ {SUBJECTS[subject_key]}, {grade} класс\n\n"
            f"Напишите условие задачи — я помогу с решением.",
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
            f"📖 {SUBJECTS[subject_key]}, {grade} класс — теория\n\n"
            f"Здесь будет список тем и материалы.",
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
            f"📝 {SUBJECTS[subject_key]}, {grade} класс — примеры\n\n"
            f"Здесь будут примеры заданий.",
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
        "Также можно пользоваться кнопками Старт / Стоп внизу экрана."
    )


async def echo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_running(context):
        await update.message.reply_text(
            "🛑 Бот остановлен. Нажми 🚀 Старт, чтобы запустить.",
            reply_markup=stopped_inline_keyboard()
        )
        return

    text = update.message.text
    if text == BTN_START:
        await resume_command(update, context)
        return
    if text == BTN_STOP:
        await stop_command(update, context)
        return

    if context.user_data.get("awaiting_task"):
        context.user_data["awaiting_task"] = False

        subject_key = context.user_data.get("subject", "")
        grade = context.user_data.get("grade", "")
        subject_name = SUBJECTS.get(subject_key, "—")
        task_text = update.message.text

        wait_msg = await update.message.reply_text(
            f"🤔 Думаю над задачей по предмету {subject_name}, {grade} класс..."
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
