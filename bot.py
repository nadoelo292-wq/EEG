import os
import logging
from datetime import datetime, timedelta
from telegram import Update, ReplyKeyboardMarkup, ReplyKeyboardRemove, InlineKeyboardMarkup, InlineKeyboardButton
from telegram.ext import (
    Application, CommandHandler, MessageHandler, CallbackQueryHandler,
    ConversationHandler, ContextTypes, filters, JobQueue
)
from database import Database

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# --- CONFIG ---
BOT_TOKEN = os.environ.get("BOT_TOKEN", "YOUR_BOT_TOKEN")
DOCTOR_CHAT_ID = int(os.environ.get("DOCTOR_CHAT_ID", "0"))

db = Database()

# --- STATES ---
(LANG, MAIN_MENU, PATIENT_TYPE, PATIENT_NAME, PATIENT_PHONE,
 PATIENT_DATE, PATIENT_TIME, CONFIRM, DOCTOR_MENU, CANCEL_SELECT) = range(10)

# --- TEXTS ---
T = {
    "uz_latin": {
        "welcome": "Assalomu alaykum! Tilni tanlang / Выберите язык:",
        "main_menu": "Asosiy menyu:",
        "book": "📅 Navbat olish",
        "my_appointments": "📋 Mening navbatlarim",
        "cancel": "❌ Navbatni bekor qilish",
        "contact": "📞 Aloqa",
        "patient_type": "Siz qanday bemorсиз?",
        "new_patient": "🆕 Yangi bemor (30 daqiqa)",
        "repeat_patient": "🔄 Takroriy bemor (15 daqiqa)",
        "result_patient": "📄 Natija ko'rish (10 daqiqa)",
        "enter_name": "Ismingizni kiriting (To'liq ism):",
        "enter_phone": "Telefon raqamingizni kiriting (+998XXXXXXXXX):",
        "choose_date": "Sanani tanlang:",
        "choose_time": "Bo'sh vaqtni tanlang:",
        "no_slots": "❌ Bu kunda bo'sh joy yo'q. Boshqa kun tanlang.",
        "confirm": "✅ Tasdiqlash",
        "back": "🔙 Orqaga",
        "booking_confirmed": "✅ Navbatingiz tasdiqlandi!\n\n📅 Sana: {date}\n🕐 Vaqt: {time}\n👤 Tur: {ptype}\n\n1 soat oldin eslatma yuboriladi.",
        "no_appointments": "Sizda hozircha navbat yo'q.",
        "reminder": "⏰ Eslatma! 1 soatdan keyin qabulingiz bor.\n📅 {date} soat {time}\nHujjatlarni unutmang!",
        "cancelled": "❌ Navbat bekor qilindi.",
        "contact_info": "📞 Shifokor: +998 XX XXX XX XX\n🕐 Qabul: har kuni 09:00 - 12:00",
        "documents": "\n\n📎 Kerakli hujjatlar:\n• Pasport\n• Avvalgi EEG natijalari (agar bo'lsa)\n• Boshqa tahlillar",
        "select_cancel": "Bekor qilmoqchi bo'lgan navbatingizni tanlang:",
    },
    "uz_cyrillic": {
        "welcome": "Assalomu alaykum! Tilni tanlang / Выберите язык:",
        "main_menu": "Асосий меню:",
        "book": "📅 Навбат олиш",
        "my_appointments": "📋 Менинг навбатларим",
        "cancel": "❌ Навбатни бекор қилиш",
        "contact": "📞 Алоқа",
        "patient_type": "Сиз қандай бемормисиз?",
        "new_patient": "🆕 Янги бемор (30 дақиқа)",
        "repeat_patient": "🔄 Такрорий бемор (15 дақиқа)",
        "result_patient": "📄 Натижа кўриш (10 дақиқа)",
        "enter_name": "Исмингизни киритинг (Тўлиқ исм):",
        "enter_phone": "Телефон рақамингизни киритинг (+998XXXXXXXXX):",
        "choose_date": "Санани танланг:",
        "choose_time": "Бўш вақтни танланг:",
        "no_slots": "❌ Бу кунда бўш жой йўқ. Бошқа кун танланг.",
        "confirm": "✅ Тасдиқлаш",
        "back": "🔙 Орқага",
        "booking_confirmed": "✅ Навбатингиз тасдиқланди!\n\n📅 Сана: {date}\n🕐 Вақт: {time}\n👤 Тур: {ptype}\n\n1 соат олдин эслатма юборилади.",
        "no_appointments": "Сизда ҳозирча навбат йўқ.",
        "reminder": "⏰ Эслатма! 1 соатдан кейин қабулингиз бор.\n📅 {date} соат {time}\nҳужжатларни унутманг!",
        "cancelled": "❌ Навбат бекор қилинди.",
        "contact_info": "📞 Шифокор: +998 XX XXX XX XX\n🕐 Қабул: ҳар куни 09:00 - 12:00",
        "documents": "\n\n📎 Керакли ҳужжатлар:\n• Паспорт\n• Аввалги ЭЭГ натижалари (агар бўлса)\n• Бошқа таҳлиллар",
        "select_cancel": "Бекор қилмоқчи бўлган навбатингизни танланг:",
    }
}

PATIENT_TYPES = {
    "uz_latin": {"new": "Yangi bemor", "repeat": "Takroriy bemor", "result": "Natija ko'rish"},
    "uz_cyrillic": {"new": "Янги бемор", "repeat": "Такрорий бемор", "result": "Натижа кўриш"},
}

DURATIONS = {"new": 30, "repeat": 15, "result": 10}


def get_lang(context):
    return context.user_data.get("lang", "uz_latin")


def t(key, context, **kwargs):
    lang = get_lang(context)
    text = T[lang].get(key, key)
    return text.format(**kwargs) if kwargs else text


def main_keyboard(context):
    lang = get_lang(context)
    return ReplyKeyboardMarkup([
        [T[lang]["book"]],
        [T[lang]["my_appointments"], T[lang]["cancel"]],
        [T[lang]["contact"]]
    ], resize_keyboard=True)


def get_available_dates():
    dates = []
    today = datetime.now().date()
    for i in range(1, 8):
        day = today + timedelta(days=i)
        if day.weekday() < 6:  # Du-Shan
            dates.append(day)
    return dates[:5]


def get_available_slots(date_str, duration):
    booked = db.get_booked_slots(date_str)
    slots = []
    start = datetime.strptime(f"{date_str} 09:00", "%Y-%m-%d %H:%M")
    end = datetime.strptime(f"{date_str} 12:00", "%Y-%m-%d %H:%M")
    current = start
    buffer_minutes = 5

    while current + timedelta(minutes=duration) <= end:
        slot_end = current + timedelta(minutes=duration + buffer_minutes)
        overlap = False
        for b_start, b_end in booked:
            bs = datetime.strptime(f"{date_str} {b_start}", "%Y-%m-%d %H:%M")
            be = datetime.strptime(f"{date_str} {b_end}", "%Y-%m-%d %H:%M")
            if not (slot_end <= bs or current >= be):
                overlap = True
                break
        if not overlap:
            slots.append(current.strftime("%H:%M"))
        current += timedelta(minutes=15)
    return slots


# ==================== HANDLERS ====================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("🇺🇿 O'zbek (lotin)", callback_data="lang_uz_latin")],
        [InlineKeyboardButton("🇺🇿 Ўзбек (кирилл)", callback_data="lang_uz_cyrillic")],
    ])
    await update.message.reply_text(
        "Assalomu alaykum! / Ассалому алайкум!\nТилни танланг / Tilni tanlang:",
        reply_markup=keyboard
    )
    return LANG


async def lang_chosen(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    lang = query.data.replace("lang_", "")
    context.user_data["lang"] = lang
    await query.message.reply_text(t("main_menu", context), reply_markup=main_keyboard(context))
    return MAIN_MENU


async def main_menu_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = get_lang(context)
    text = update.message.text

    if text == T[lang]["book"]:
        keyboard = ReplyKeyboardMarkup([
            [T[lang]["new_patient"]],
            [T[lang]["repeat_patient"]],
            [T[lang]["result_patient"]],
            [T[lang]["back"]]
        ], resize_keyboard=True)
        await update.message.reply_text(t("patient_type", context), reply_markup=keyboard)
        return PATIENT_TYPE

    elif text == T[lang]["my_appointments"]:
        user_id = update.effective_user.id
        appts = db.get_user_appointments(user_id)
        if not appts:
            await update.message.reply_text(t("no_appointments", context), reply_markup=main_keyboard(context))
        else:
            msg = "📋 Sizning navbatlaringiz:\n\n" if lang == "uz_latin" else "📋 Сизнинг навбатларингиз:\n\n"
            for a in appts:
                msg += f"📅 {a['date']} | 🕐 {a['time']} | {a['ptype']}\n"
            await update.message.reply_text(msg, reply_markup=main_keyboard(context))
        return MAIN_MENU

    elif text == T[lang]["cancel"]:
        user_id = update.effective_user.id
        appts = db.get_user_appointments(user_id)
        if not appts:
            await update.message.reply_text(t("no_appointments", context), reply_markup=main_keyboard(context))
            return MAIN_MENU
        context.user_data["appts_to_cancel"] = appts
        keyboard = []
        for a in appts:
            keyboard.append([InlineKeyboardButton(
                f"❌ {a['date']} {a['time']} - {a['ptype']}",
                callback_data=f"cancel_{a['id']}"
            )])
        await update.message.reply_text(
            t("select_cancel", context),
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return CANCEL_SELECT

    elif text == T[lang]["contact"]:
        await update.message.reply_text(t("contact_info", context), reply_markup=main_keyboard(context))
        return MAIN_MENU

    return MAIN_MENU


async def cancel_selected(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    appt_id = int(query.data.replace("cancel_", ""))
    db.cancel_appointment(appt_id)
    await query.message.reply_text(t("cancelled", context), reply_markup=main_keyboard(context))
    return MAIN_MENU


async def patient_type_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = get_lang(context)
    text = update.message.text

    if text == T[lang]["back"]:
        await update.message.reply_text(t("main_menu", context), reply_markup=main_keyboard(context))
        return MAIN_MENU

    type_map = {
        T[lang]["new_patient"]: "new",
        T[lang]["repeat_patient"]: "repeat",
        T[lang]["result_patient"]: "result",
    }

    if text not in type_map:
        return PATIENT_TYPE

    context.user_data["ptype_key"] = type_map[text]
    context.user_data["ptype_label"] = PATIENT_TYPES[lang][type_map[text]]
    await update.message.reply_text(t("enter_name", context), reply_markup=ReplyKeyboardRemove())
    return PATIENT_NAME


async def patient_name_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["name"] = update.message.text.strip()
    await update.message.reply_text(t("enter_phone", context))
    return PATIENT_PHONE


async def patient_phone_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["phone"] = update.message.text.strip()
    dates = get_available_dates()
    keyboard = [[d.strftime("%d.%m.%Y (%A)")] for d in dates]
    keyboard.append([t("back", context)])
    await update.message.reply_text(
        t("choose_date", context),
        reply_markup=ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    )
    context.user_data["available_dates"] = {d.strftime("%d.%m.%Y (%A)"): d.strftime("%Y-%m-%d") for d in dates}
    return PATIENT_DATE


async def patient_date_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = get_lang(context)
    text = update.message.text
    if text == T[lang]["back"]:
        await update.message.reply_text(t("main_menu", context), reply_markup=main_keyboard(context))
        return MAIN_MENU

    date_map = context.user_data.get("available_dates", {})
    if text not in date_map:
        return PATIENT_DATE

    date_str = date_map[text]
    context.user_data["date"] = date_str
    context.user_data["date_display"] = text

    duration = DURATIONS[context.user_data["ptype_key"]]
    slots = get_available_slots(date_str, duration)

    if not slots:
        await update.message.reply_text(t("no_slots", context))
        return PATIENT_DATE

    keyboard = [[s] for s in slots]
    keyboard.append([t("back", context)])
    await update.message.reply_text(
        t("choose_time", context),
        reply_markup=ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    )
    context.user_data["available_slots"] = slots
    return PATIENT_TIME


async def patient_time_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = get_lang(context)
    text = update.message.text
    if text == T[lang]["back"]:
        return PATIENT_DATE

    if text not in context.user_data.get("available_slots", []):
        return PATIENT_TIME

    context.user_data["time"] = text
    ud = context.user_data

    summary = (
        f"📋 Ma'lumotlar:\n\n"
        f"👤 Ism: {ud['name']}\n"
        f"📞 Tel: {ud['phone']}\n"
        f"📅 Sana: {ud['date_display']}\n"
        f"🕐 Vaqt: {ud['time']}\n"
        f"🏥 Tur: {ud['ptype_label']}"
    ) if lang == "uz_latin" else (
        f"📋 Маълумотлар:\n\n"
        f"👤 Исм: {ud['name']}\n"
        f"📞 Тел: {ud['phone']}\n"
        f"📅 Сана: {ud['date_display']}\n"
        f"🕐 Вақт: {ud['time']}\n"
        f"🏥 Тур: {ud['ptype_label']}"
    )

    keyboard = ReplyKeyboardMarkup([[t("confirm", context), t("back", context)]], resize_keyboard=True)
    await update.message.reply_text(summary, reply_markup=keyboard)
    return CONFIRM


async def confirm_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = get_lang(context)
    text = update.message.text

    if text == T[lang]["back"]:
        await update.message.reply_text(t("main_menu", context), reply_markup=main_keyboard(context))
        return MAIN_MENU

    if text != T[lang]["confirm"]:
        return CONFIRM

    ud = context.user_data
    user_id = update.effective_user.id
    duration = DURATIONS[ud["ptype_key"]]

    appt_id = db.create_appointment(
        user_id=user_id,
        name=ud["name"],
        phone=ud["phone"],
        date=ud["date"],
        time=ud["time"],
        ptype=ud["ptype_label"],
        duration=duration,
        lang=lang
    )

    # Reminder job
    appt_datetime = datetime.strptime(f"{ud['date']} {ud['time']}", "%Y-%m-%d %H:%M")
    reminder_time = appt_datetime - timedelta(hours=1)
    now = datetime.now()
    if reminder_time > now:
        delay = (reminder_time - now).total_seconds()
        context.application.job_queue.run_once(
            send_reminder,
            when=delay,
            data={"chat_id": user_id, "date": ud["date_display"], "time": ud["time"], "lang": lang},
            name=f"reminder_{appt_id}"
        )

    # Notify doctor
    if DOCTOR_CHAT_ID:
        doc_msg = (
            f"🔔 Yangi navbat!\n\n"
            f"👤 {ud['name']}\n"
            f"📞 {ud['phone']}\n"
            f"📅 {ud['date_display']} | 🕐 {ud['time']}\n"
            f"🏥 {ud['ptype_label']} ({duration} daq)"
        )
        try:
            await context.bot.send_message(chat_id=DOCTOR_CHAT_ID, text=doc_msg)
        except Exception as e:
            logger.error(f"Doctor notify error: {e}")

    await update.message.reply_text(
        t("booking_confirmed", context, date=ud["date_display"], time=ud["time"], ptype=ud["ptype_label"]) + t("documents", context),
        reply_markup=main_keyboard(context)
    )
    return MAIN_MENU


async def send_reminder(context: ContextTypes.DEFAULT_TYPE):
    data = context.job.data
    lang = data["lang"]
    text = T[lang]["reminder"].format(date=data["date"], time=data["time"])
    try:
        await context.bot.send_message(chat_id=data["chat_id"], text=text)
    except Exception as e:
        logger.error(f"Reminder error: {e}")


# ==================== DOCTOR COMMANDS ====================

async def doctor_today(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != DOCTOR_CHAT_ID:
        return
    today = datetime.now().strftime("%Y-%m-%d")
    appts = db.get_appointments_by_date(today)
    if not appts:
        await update.message.reply_text("📭 Bugun navbat yo'q.")
        return
    msg = f"📅 Bugun ({datetime.now().strftime('%d.%m.%Y')}) navbatlar:\n\n"
    for a in appts:
        status = "✅" if a["done"] else "⏳"
        msg += f"{status} {a['time']} | {a['name']} | {a['phone']} | {a['ptype']}\n"
    await update.message.reply_text(msg)


async def doctor_done(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != DOCTOR_CHAT_ID:
        return
    args = context.args
    if not args:
        await update.message.reply_text("Ishlatish: /done <vaqt>\nMisol: /done 09:30")
        return
    time_str = args[0]
    today = datetime.now().strftime("%Y-%m-%d")
    db.mark_done(today, time_str)
    await update.message.reply_text(f"✅ {time_str} — bajarildi deb belgilandi.")


async def doctor_slots(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != DOCTOR_CHAT_ID:
        return
    today = datetime.now().strftime("%Y-%m-%d")
    slots = get_available_slots(today, 15)
    if not slots:
        await update.message.reply_text("❌ Bugun bo'sh joy qolmagan.")
    else:
        await update.message.reply_text("🟢 Bo'sh vaqtlar:\n" + "\n".join(slots))


async def cancel_conv(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(t("main_menu", context), reply_markup=main_keyboard(context))
    return MAIN_MENU


# ==================== MAIN ====================

def main():
    app = Application.builder().token(BOT_TOKEN).build()

    conv = ConversationHandler(
        entry_points=[CommandHandler("start", start)],
        states={
            LANG: [CallbackQueryHandler(lang_chosen, pattern="^lang_")],
            MAIN_MENU: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, main_menu_handler),
                CallbackQueryHandler(cancel_selected, pattern="^cancel_"),
            ],
            PATIENT_TYPE: [MessageHandler(filters.TEXT & ~filters.COMMAND, patient_type_handler)],
            PATIENT_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, patient_name_handler)],
            PATIENT_PHONE: [MessageHandler(filters.TEXT & ~filters.COMMAND, patient_phone_handler)],
            PATIENT_DATE: [MessageHandler(filters.TEXT & ~filters.COMMAND, patient_date_handler)],
            PATIENT_TIME: [MessageHandler(filters.TEXT & ~filters.COMMAND, patient_time_handler)],
            CONFIRM: [MessageHandler(filters.TEXT & ~filters.COMMAND, confirm_handler)],
            CANCEL_SELECT: [CallbackQueryHandler(cancel_selected, pattern="^cancel_")],
        },
        fallbacks=[CommandHandler("cancel", cancel_conv)],
        allow_reentry=True,
    )

    app.add_handler(conv)
    app.add_handler(CommandHandler("bugun", doctor_today))
    app.add_handler(CommandHandler("done", doctor_done))
    app.add_handler(CommandHandler("slots", doctor_slots))

    logger.info("Bot ishga tushdi...")
    app.run_polling()


if __name__ == "__main__":
    main()
