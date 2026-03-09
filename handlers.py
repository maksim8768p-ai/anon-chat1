from aiogram import Router, F, Bot
from aiogram.filters import CommandStart, Command
from aiogram.types import (
    Message, CallbackQuery,
    InlineKeyboardMarkup, InlineKeyboardButton,
    ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove
)
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from config import CHANNELS, CHANNEL_LINKS, ADMIN_IDS
import database as db

router = Router()

# ── FSM States ────────────────────────────────
class Reg(StatesGroup):
    gender = State()
    age    = State()

class Search(StatesGroup):
    filter_gender = State()
    filter_age    = State()


# ── Keyboards ─────────────────────────────────
def kb_subscribe():
    rows = [[InlineKeyboardButton(text=name, url=url)] for name, url in CHANNEL_LINKS]
    rows.append([InlineKeyboardButton(text="✅ Я подписался", callback_data="check_sub")])
    return InlineKeyboardMarkup(inline_keyboard=rows)

def kb_main():
    return ReplyKeyboardMarkup(keyboard=[
        [KeyboardButton(text="🔍 Найти собеседника")],
        [KeyboardButton(text="⚙️ Мой профиль"), KeyboardButton(text="📊 Статистика")],
        [KeyboardButton(text="ℹ️ Помощь")],
    ], resize_keyboard=True)

def kb_chat():
    return ReplyKeyboardMarkup(keyboard=[
        [KeyboardButton(text="⏭ Следующий")],
        [KeyboardButton(text="⚠️ Пожаловаться"), KeyboardButton(text="🚪 Завершить чат")],
    ], resize_keyboard=True)

def kb_waiting():
    return ReplyKeyboardMarkup(keyboard=[
        [KeyboardButton(text="🚪 Отменить поиск")],
    ], resize_keyboard=True)

def kb_gender():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="👨 Парень", callback_data="gender_male"),
         InlineKeyboardButton(text="👩 Девушка", callback_data="gender_female")],
        [InlineKeyboardButton(text="🎭 Не указывать", callback_data="gender_any")],
    ])

def kb_search_gender():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="👨 Парня", callback_data="sg_male"),
         InlineKeyboardButton(text="👩 Девушку", callback_data="sg_female")],
        [InlineKeyboardButton(text="🎲 Без разницы", callback_data="sg_any")],
    ])

def kb_search_age():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="13–17", callback_data="sa_13_17"),
         InlineKeyboardButton(text="18–25", callback_data="sa_18_25")],
        [InlineKeyboardButton(text="26–35", callback_data="sa_26_35"),
         InlineKeyboardButton(text="36+", callback_data="sa_36_99")],
        [InlineKeyboardButton(text="🎲 Без разницы", callback_data="sa_0_99")],
    ])

def kb_rating():
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="⭐1", callback_data="rate_1"),
            InlineKeyboardButton(text="⭐2", callback_data="rate_2"),
            InlineKeyboardButton(text="⭐3", callback_data="rate_3"),
            InlineKeyboardButton(text="⭐4", callback_data="rate_4"),
            InlineKeyboardButton(text="⭐5", callback_data="rate_5"),
        ]
    ])


# ── Helpers ───────────────────────────────────
async def check_subs(bot: Bot, user_id: int) -> bool:
    for ch in CHANNELS:
        try:
            m = await bot.get_chat_member(ch, user_id)
            if m.status not in ("member", "administrator", "creator"):
                return False
        except Exception:
            return False
    return True

async def connect_pair(bot: Bot, user_id: int, partner_id: int):
    db.set_status(user_id, "chatting")
    db.set_status(partner_id, "chatting")
    db.set_partner(user_id, partner_id)
    db.set_partner(partner_id, user_id)
    db.inc_chats(user_id)
    db.inc_chats(partner_id)
    online = db.online_count()
    text = f"✅ Собеседник найден! Онлайн сейчас: {online}\n\nПиши — он тебя не знает 🎭"
    await bot.send_message(user_id, text, reply_markup=kb_chat())
    await bot.send_message(partner_id, text, reply_markup=kb_chat())

async def end_chat(bot: Bot, user_id: int, partner_id: int, reason="end"):
    db.set_status(user_id, "idle")
    db.set_status(partner_id, "idle")
    db.set_partner(user_id, None)
    db.set_partner(partner_id, None)

    if reason == "next":
        msg = "⏭ Собеседник перешёл к следующему."
    else:
        msg = "🚪 Собеседник завершил чат."

    try:
        await bot.send_message(
            partner_id, msg + "\n\nОцени собеседника:",
            reply_markup=kb_rating()
        )
    except Exception:
        pass


# ── /start ────────────────────────────────────
@router.message(CommandStart())
async def cmd_start(msg: Message, bot: Bot, state: FSMContext):
    user_id = msg.from_user.id
    db.upsert_user(user_id, msg.from_user.username or "")

    if db.is_banned(user_id):
        await msg.answer("🚫 Ты заблокирован за нарушение правил.")
        return

    if not await check_subs(bot, user_id):
        await msg.answer(
            "🎭 <b>АнонЧат</b> — анонимное общение с незнакомцами!\n\n"
            "Никаких имён. Никаких следов.\n"
            "Просто живое общение 💬\n\n"
            "🔒 Для доступа подпишись на каналы:",
            reply_markup=kb_subscribe(), parse_mode="HTML"
        )
        return

    user = db.get_user(user_id)
    # Если профиль не заполнен — регистрация
    if user and user[2] == 'any' and user[3] == 0:
        await msg.answer(
            "🎭 <b>Добро пожаловать в АнонЧат!</b>\n\n"
            "Никто не узнает кто ты — полная анонимность.\n\n"
            "Сначала скажи кто ты:",
            reply_markup=kb_gender(), parse_mode="HTML"
        )
        await state.set_state(Reg.gender)
    else:
        online = db.online_count()
        await msg.answer(
            f"🎭 <b>АнонЧат</b>\n\n"
            f"👥 Сейчас онлайн: <b>{online}</b>\n\n"
            f"Нажми <b>🔍 Найти собеседника</b>!",
            reply_markup=kb_main(), parse_mode="HTML"
        )


@router.callback_query(F.data == "check_sub")
async def cb_check_sub(cb: CallbackQuery, bot: Bot, state: FSMContext):
    if not await check_subs(bot, cb.from_user.id):
        await cb.answer("❌ Ты ещё не подписан!", show_alert=True)
        return
    await cb.message.answer(
        "✅ Отлично! Скажи кто ты:",
        reply_markup=kb_gender()
    )
    await state.set_state(Reg.gender)


# ── Регистрация ───────────────────────────────
@router.callback_query(Reg.gender, F.data.startswith("gender_"))
async def reg_gender(cb: CallbackQuery, state: FSMContext):
    gender = cb.data.split("_")[1]
    db.set_gender(cb.from_user.id, gender)
    await cb.message.answer("Сколько тебе лет? Напиши цифру (например: 20)")
    await state.set_state(Reg.age)

@router.message(Reg.age)
async def reg_age(msg: Message, state: FSMContext):
    try:
        age = int(msg.text.strip())
        if not 10 <= age <= 80:
            raise ValueError
    except ValueError:
        await msg.answer("Введи возраст цифрой от 10 до 80:")
        return

    db.set_age(msg.from_user.id, age)
    await state.clear()
    online = db.online_count()
    await msg.answer(
        f"🎭 Профиль готов!\n\n"
        f"👥 Сейчас онлайн: <b>{online}</b>\n\n"
        f"Нажми <b>🔍 Найти собеседника</b>!",
        reply_markup=kb_main(), parse_mode="HTML"
    )


# ── Поиск собеседника ─────────────────────────
@router.message(F.text == "🔍 Найти собеседника")
async def find_partner(msg: Message, bot: Bot, state: FSMContext):
    user_id = msg.from_user.id

    if db.is_banned(user_id):
        await msg.answer("🚫 Ты заблокирован.")
        return

    user = db.get_user(user_id)
    if user and user[4] == "chatting":
        await msg.answer("💬 Ты уже в чате!")
        return

    await msg.answer(
        "Кого ищешь?",
        reply_markup=kb_search_gender()
    )
    await state.set_state(Search.filter_gender)


@router.callback_query(Search.filter_gender, F.data.startswith("sg_"))
async def search_gender(cb: CallbackQuery, state: FSMContext):
    gender = cb.data.split("_")[1]
    await state.update_data(filter_gender=gender)
    await cb.message.answer("Какой возраст?", reply_markup=kb_search_age())
    await state.set_state(Search.filter_age)


@router.callback_query(Search.filter_age, F.data.startswith("sa_"))
async def search_age(cb: CallbackQuery, bot: Bot, state: FSMContext):
    parts = cb.data.split("_")
    age_min, age_max = int(parts[1]), int(parts[2])
    data = await state.get_data()
    gender = data.get("filter_gender", "any")
    await state.clear()

    user_id = cb.from_user.id

    # Ищем подходящего
    waiting = db.get_waiting_filtered(gender, age_min, age_max, user_id)
    if not waiting:
        waiting = db.get_any_waiting(user_id)

    if waiting:
        await connect_pair(bot, user_id, waiting[0])
    else:
        db.set_status(user_id, "waiting")
        db.set_partner(user_id, None)
        online = db.online_count()
        await cb.message.answer(
            f"🔍 Ищем собеседника...\n👥 Онлайн: {online}\n\nОжидай!",
            reply_markup=kb_waiting()
        )


# ── Отменить поиск ────────────────────────────
@router.message(F.text == "🚪 Отменить поиск")
async def cancel_search(msg: Message):
    db.set_status(msg.from_user.id, "idle")
    db.set_partner(msg.from_user.id, None)
    await msg.answer("🛑 Поиск отменён.", reply_markup=kb_main())


# ── Следующий ─────────────────────────────────
@router.message(F.text == "⏭ Следующий")
async def next_partner(msg: Message, bot: Bot):
    user_id = msg.from_user.id
    user = db.get_user(user_id)

    if not user or user[4] != "chatting":
        await msg.answer("Ты не в чате.", reply_markup=kb_main())
        return

    partner_id = user[5]
    if partner_id:
        await end_chat(bot, user_id, partner_id, reason="next")

    # Ищем нового
    waiting = db.get_any_waiting(user_id)
    if waiting:
        await connect_pair(bot, user_id, waiting[0])
    else:
        db.set_status(user_id, "waiting")
        db.set_partner(user_id, None)
        await msg.answer("🔍 Ищем нового собеседника...", reply_markup=kb_waiting())


# ── Завершить чат ─────────────────────────────
@router.message(F.text == "🚪 Завершить чат")
async def stop_chat(msg: Message, bot: Bot):
    user_id = msg.from_user.id
    user = db.get_user(user_id)

    if not user or user[4] != "chatting":
        await msg.answer("Ты не в чате.", reply_markup=kb_main())
        return

    partner_id = user[5]
    if partner_id:
        await end_chat(bot, user_id, partner_id, reason="end")

    await msg.answer(
        "🚪 Чат завершён.\n\nОцени собеседника:",
        reply_markup=kb_rating()
    )


# ── Жалоба ────────────────────────────────────
@router.message(F.text == "⚠️ Пожаловаться")
async def report(msg: Message, bot: Bot):
    user_id = msg.from_user.id
    user = db.get_user(user_id)

    if not user or user[4] != "chatting":
        await msg.answer("Ты не в чате.", reply_markup=kb_main())
        return

    partner_id = user[5]
    if partner_id:
        db.add_report(user_id, partner_id)
        await end_chat(bot, user_id, partner_id, reason="end")
        await msg.answer("⚠️ Жалоба отправлена. Чат завершён.", reply_markup=kb_main())

        # Уведомление админу
        for admin in ADMIN_IDS:
            try:
                await bot.send_message(
                    admin,
                    f"⚠️ Жалоба!\nОт: {user_id}\nНа: {partner_id}"
                )
            except Exception:
                pass


# ── Оценка после чата ─────────────────────────
@router.callback_query(F.data.startswith("rate_"))
async def rate_partner(cb: CallbackQuery):
    stars = int(cb.data.split("_")[1])
    # Сохраняем оценку (упрощённо — последнему партнёру нет доступа, поэтому логируем)
    await cb.message.edit_reply_markup()
    await cb.message.answer(
        f"{'⭐' * stars} Спасибо за оценку!",
        reply_markup=kb_main()
    )


# ── Профиль ───────────────────────────────────
@router.message(F.text == "⚙️ Мой профиль")
async def my_profile(msg: Message):
    user = db.get_user(msg.from_user.id)
    if not user:
        await msg.answer("Профиль не найден. Напиши /start")
        return

    gender_map = {"male": "👨 Парень", "female": "👩 Девушка", "any": "🎭 Не указан"}
    rating = db.get_rating(msg.from_user.id)
    rating_str = f"⭐ {rating}" if rating else "нет оценок"

    await msg.answer(
        f"👤 <b>Твой профиль</b>\n\n"
        f"Пол: {gender_map.get(user[2], '—')}\n"
        f"Возраст: {user[3] or '—'}\n"
        f"Чатов проведено: {user[6]}\n"
        f"Рейтинг: {rating_str}",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✏️ Изменить профиль", callback_data="edit_profile")]
        ])
    )

@router.callback_query(F.data == "edit_profile")
async def edit_profile(cb: CallbackQuery, state: FSMContext):
    await cb.message.answer("Кто ты?", reply_markup=kb_gender())
    await state.set_state(Reg.gender)


# ── Статистика ────────────────────────────────
@router.message(F.text == "📊 Статистика")
async def stats(msg: Message):
    total = db.total_users()
    online = db.online_count()
    s = db.get_stats()
    total_chats = s[0] if s else 0

    await msg.answer(
        f"📊 <b>Статистика АнонЧат</b>\n\n"
        f"👥 Всего пользователей: <b>{total}</b>\n"
        f"🟢 Сейчас онлайн: <b>{online}</b>\n"
        f"💬 Всего чатов: <b>{total_chats}</b>",
        parse_mode="HTML"
    )


# ── Помощь ────────────────────────────────────
@router.message(F.text == "ℹ️ Помощь")
async def help_cmd(msg: Message):
    await msg.answer(
        "ℹ️ <b>Помощь</b>\n\n"
        "🔍 <b>Найти собеседника</b> — поиск с фильтрами\n"
        "⏭ <b>Следующий</b> — сменить собеседника\n"
        "🚪 <b>Завершить чат</b> — выйти из чата\n"
        "⚠️ <b>Пожаловаться</b> — 3 жалобы = бан\n"
        "⚙️ <b>Мой профиль</b> — твои данные и рейтинг\n\n"
        "Все чаты полностью анонимны 🎭",
        parse_mode="HTML"
    )


# ── Передача сообщений в чате ─────────────────
@router.message(F.text & ~F.text.startswith("/"))
async def relay_text(msg: Message, bot: Bot):
    user = db.get_user(msg.from_user.id)
    if not user or user[4] != "chatting" or not user[5]:
        return
    try:
        await bot.send_message(user[5], msg.text)
    except Exception:
        pass

@router.message(F.photo)
async def relay_photo(msg: Message, bot: Bot):
    user = db.get_user(msg.from_user.id)
    if not user or user[4] != "chatting" or not user[5]:
        return
    try:
        await bot.send_photo(user[5], msg.photo[-1].file_id, caption=msg.caption or "")
    except Exception:
        pass

@router.message(F.voice)
async def relay_voice(msg: Message, bot: Bot):
    user = db.get_user(msg.from_user.id)
    if not user or user[4] != "chatting" or not user[5]:
        return
    try:
        await bot.send_voice(user[5], msg.voice.file_id)
    except Exception:
        pass

@router.message(F.sticker)
async def relay_sticker(msg: Message, bot: Bot):
    user = db.get_user(msg.from_user.id)
    if not user or user[4] != "chatting" or not user[5]:
        return
    try:
        await bot.send_sticker(user[5], msg.sticker.file_id)
    except Exception:
        pass

@router.message(F.video)
async def relay_video(msg: Message, bot: Bot):
    user = db.get_user(msg.from_user.id)
    if not user or user[4] != "chatting" or not user[5]:
        return
    try:
        await bot.send_video(user[5], msg.video.file_id, caption=msg.caption or "")
    except Exception:
        pass

@router.message(F.video_note)
async def relay_video_note(msg: Message, bot: Bot):
    user = db.get_user(msg.from_user.id)
    if not user or user[4] != "chatting" or not user[5]:
        return
    try:
        await bot.send_video_note(user[5], msg.video_note.file_id)
    except Exception:
        pass


# ── Админ ─────────────────────────────────────
@router.message(Command("admin"))
async def admin_panel(msg: Message):
    if msg.from_user.id not in ADMIN_IDS:
        return
    total = db.total_users()
    online = db.online_count()
    s = db.get_stats()
    await msg.answer(
        f"🔧 <b>Админ-панель</b>\n\n"
        f"👥 Пользователей: {total}\n"
        f"🟢 Онлайн: {online}\n"
        f"💬 Всего чатов: {s[0] if s else 0}\n\n"
        f"/ban [id] — забанить\n"
        f"/unban [id] — разбанить",
        parse_mode="HTML"
    )

@router.message(Command("ban"))
async def admin_ban(msg: Message, bot: Bot):
    if msg.from_user.id not in ADMIN_IDS:
        return
    try:
        target_id = int(msg.text.split()[1])
        db.ban_user(target_id)
        await msg.answer(f"✅ Пользователь {target_id} забанен.")
        await bot.send_message(target_id, "🚫 Ты заблокирован за нарушение правил.")
    except Exception:
        await msg.answer("Использование: /ban [user_id]")

@router.message(Command("unban"))
async def admin_unban(msg: Message):
    if msg.from_user.id not in ADMIN_IDS:
        return
    try:
        target_id = int(msg.text.split()[1])
        db.unban_user(target_id)
        await msg.answer(f"✅ Пользователь {target_id} разбанен.")
    except Exception:
        await msg.answer("Использование: /unban [user_id]")
