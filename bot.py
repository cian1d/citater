import logging
import os
import random
import sys
import signal
from pathlib import Path
import asyncio

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes

# Включим логирование
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO,
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('bot.log')
    ]
)
logger = logging.getLogger(__name__)

# Токен из переменных окружения
TOKEN = os.environ.get('BOT_TOKEN', '8295546782:AAG2NTcrLOiECR9FV7gxGx28FheFNNkvnkU')

# Глобальные переменные
quotes = []
names = []
user_current_question = {}
application = None  # Глобальная ссылка на приложение


def load_quotes():
    """Загрузка цитат из файла"""
    global quotes, names
    quotes = []
    names = []
    flag = False
    q = ''

    base_dir = Path(__file__).parent
    quotes_file = base_dir / 'quotes.txt'

    try:
        with open(quotes_file, 'r', encoding='utf-8') as f:
            for s in f:
                line = s.rstrip('\n')
                if line == '':
                    continue
                if line[0] == '%':
                    if not flag:
                        flag = True
                        continue
                    else:
                        flag = False
                        nms = []
                        for i in range(len(q)):
                            if q[i] == '[':
                                nm = ''
                                for j in range(i + 1, len(q)):
                                    if q[j] != ']':
                                        nm += q[j]
                                    else:
                                        break
                                nms.append(nm)
                        names.extend(nms)
                        quotes.append(q)
                        q = ''
                else:
                    if flag:
                        q += line + '\n'

        names = list(set(names))
        logger.info(f"Загружено цитат: {len(quotes)}, уникальных имен: {len(names)}")

    except FileNotFoundError:
        logger.error(f"Файл quotes.txt не найден")
        quotes.append("Тестовая цитата [ТестовыйАвтор]")
        names = ["ТестовыйАвтор"]
    except Exception as e:
        logger.error(f"Ошибка при загрузке: {e}")
        quotes.append("Тестовая цитата [ТестовыйАвтор]")
        names = ["ТестовыйАвтор"]


async def quiz(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Генерация викторины"""
    user_id = update.effective_user.id

    if not quotes:
        load_quotes()

    if not quotes:
        if update.callback_query:
            await update.callback_query.message.reply_text("Извините, цитаты не загружены.")
        else:
            await update.message.reply_text("Извините, цитаты не загружены.")
        return

    # Выбираем случайную цитату
    s = random.choice(quotes)
    rquote = ''
    qtrs = []

    i = 0
    while i < len(s):
        if s[i] != '[':
            rquote += s[i]
            i += 1
        else:
            qtr = ''
            for j in range(i + 1, len(s)):
                if s[j] != ']':
                    qtr += s[j]
                else:
                    i = j + 1
                    break
            if qtr not in qtrs:
                qtrs.append(qtr)
            rquote += f'[Quoter{len(qtrs)}]'

    correct = ', '.join(qtrs)
    user_current_question[user_id] = correct

    # Генерируем варианты ответов
    variants = [qtrs.copy()]

    while len(variants) < 4:
        new_variant = []
        available_names = [n for n in names if n not in qtrs]
        if not available_names:
            break

        for _ in range(len(qtrs)):
            if available_names:
                name = random.choice(available_names)
                new_variant.append(name)
                available_names.remove(name)

        if new_variant and new_variant not in variants:
            variants.append(new_variant)

    while len(variants) < 4:
        if len(variants) < 4:
            variants.append([random.choice(names)])

    random.shuffle(variants)

    # Создаем клавиатуру
    keyboard = []
    for option in variants:
        varik = ', '.join(option)
        user_ans = varik

        if len(user_ans.encode('utf-8')) > 50:
            user_ans = user_ans[:30] + "..."

        keyboard.append([InlineKeyboardButton(varik, callback_data=f'answer_{user_ans}')])

    reply_markup = InlineKeyboardMarkup(keyboard)

    if update.callback_query:
        message = update.callback_query.message
    else:
        message = update.message

    await message.reply_text(
        f"Цитата:\n{rquote}\nКто её сказал?",
        reply_markup=reply_markup
    )


async def handle_answer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик ответов"""
    user_id = update.effective_user.id
    query = update.callback_query

    await query.answer()

    user_answer = query.data[7:]  # Убираем 'answer_'
    correct_answer = user_current_question.get(user_id, "Неизвестно")

    if user_answer == correct_answer or user_answer in correct_answer:
        message = f"Верно! Это цитата от - {correct_answer}"
    else:
        message = f"Неверно. Это цитата от - {correct_answer}"

    if user_id in user_current_question:
        del user_current_question[user_id]

    keyboard = [[InlineKeyboardButton('Еще цитата', callback_data='quiz')]]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await query.message.reply_text(text=message, reply_markup=reply_markup)


async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик общих кнопок"""
    query = update.callback_query
    await query.answer()

    if query.data == 'quiz':
        await quiz(update, context)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /start"""
    welcome_text = (
        "👋 Привет! Я бот-викторина по цитатам.\n\n"
        "Я покажу тебе случайную цитату, а ты попробуешь угадать, кто её сказал.\n\n"
        "Команды:\n"
        "/start - это сообщение\n"
        "/quiz - начать викторину\n\n"
        "Нажми /quiz чтобы начать!"
    )

    keyboard = [[InlineKeyboardButton('Начать викторину', callback_data='quiz')]]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await update.message.reply_text(welcome_text, reply_markup=reply_markup)


async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик ошибок"""
    logger.error(f"Ошибка: {context.error}", exc_info=context.error)


def signal_handler(signum, frame):
    """Обработчик сигналов для корректного завершения"""
    logger.info(f"Получен сигнал {signum}, завершаем бота...")
    if application:
        # Запускаем остановку в асинхронном контексте
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(application.stop())
        loop.run_until_complete(application.shutdown())
    sys.exit(0)


def main():
    """Основная функция запуска бота"""
    global application

    # Настраиваем обработчики сигналов
    signal.signal(signal.SIGTERM, signal_handler)
    signal.signal(signal.SIGINT, signal_handler)

    # Загружаем цитаты
    load_quotes()

    if not TOKEN or TOKEN == '8295546782:AAG2NTcrLOiECR9FV7gxGx28FheFNNkvnkU':
        logger.warning("Используется токен по умолчанию!")

    try:
        # Создаем приложение с более старым подходом (менее проблемный)
        application = Application.builder().token(TOKEN).build()

        # Добавляем обработчики
        application.add_handler(CommandHandler("start", start))
        application.add_handler(CommandHandler("quiz", quiz))
        application.add_handler(CallbackQueryHandler(handle_answer, pattern="^answer_"))
        application.add_handler(CallbackQueryHandler(button_callback))

        application.add_error_handler(error_handler)

        logger.info("Бот запускается...")

        # Более простой запуск
        application.run_polling(
            allowed_updates=Update.ALL_TYPES,
            drop_pending_updates=True,
            close_loop=False  # Важно для PythonAnywhere
        )

    except KeyboardInterrupt:
        logger.info("Бот остановлен пользователем")
    except Exception as e:
        logger.error(f"Критическая ошибка: {e}", exc_info=True)
        sys.exit(1)
    finally:
        logger.info("Бот завершил работу")


if __name__ == '__main__':
    main()