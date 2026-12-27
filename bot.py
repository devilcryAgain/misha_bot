import logging
from pathlib import Path

from gigachat import GigaChat
from gigachat.models import Chat, Messages, MessagesRole

from telegram import Update
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    filters, ContextTypes,
)

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# ========== 配置 ==========
TOKEN = "9284766898:AAHydkJ4Fu74CBavAV7Qv1OLMtcKYjiy11M"
GIGACHAT_CREDENTIALS = "MDFhMGE1NmYtNGE0ZS03YmUxLTg1MDgtYTExMmRjYmZkMDkwOjM2NjJlZWJjLTY0NjctNGNmOC1hMGFlLWMwNTc0OWQ3ZTJmNw=="

# ========== Загрузка RULES.md ==========
RULES_PATH = Path(__file__).parent / "RULES.md"


def load_rules() -> str:
    try:
        rules = RULES_PATH.read_text(encoding="utf-8").strip()
        logger.info("RULES.md загружен (%d символов)", len(rules))
        return rules
    except FileNotFoundError:
        logger.warning("RULES.md не найден — использую пустые правила")
        return ""


RULES_TEXT = load_rules()

giga_client = GigaChat(
    credentials=GIGACHAT_CREDENTIALS,
    scope="GIGACHAT_API_PERS",
    model="GigaChat-2",
    verify_ssl_certs=False,
)


# ========== Запрос к GigaChat ==========
def ask_gigachat(user_text: str) -> str:
    system_prompt = (
        "Ты — помощник по учёбе. Строго соблюдай правила ниже.\n\n"
        f"{RULES_TEXT}"
    )

    try:
        chat = Chat(
            messages=[
                Messages(role=MessagesRole.SYSTEM, content=system_prompt),
                Messages(role=MessagesRole.USER, content=user_text),
            ]
        )
        response = giga_client.chat(chat)
        answer = response.choices[0].message.content
        return answer.strip() if answer else "Модель вернула пустой ответ."
    except Exception as e:
        logger.error("GigaChat API error: %s", e)
        return "Не удалось получить ответ от GigaChat. Попробуйте позже."


# ========== Обработчики ==========
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "Привет! Я чат-бот Reshatel.\n"
        "Напиши условие задачи — я помогу с решением."
    )


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_text = update.message.text
    wait_msg = await update.message.reply_text("🤔 Думаю...")

    answer = ask_gigachat(user_text)

    # Telegram ограничивает сообщение 4096 символами
    if len(answer) <= 4096:
        await wait_msg.edit_text(answer)
    else:
        await wait_msg.edit_text(answer[:4096] + "\n\n... (ответ обрезан)")


def main() -> None:
    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    app.run_polling()


if __name__ == "__main__":
    main()
