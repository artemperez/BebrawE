import os
import logging
import json
import re
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from collections import defaultdict

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, MessageHandler, filters,
    CallbackQueryHandler, ContextTypes, ConversationHandler
)

# ==================== НАСТРОЙКА ====================
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Токен бота
BOT_TOKEN = "8508544328:AAEc-lYux_hf8pn1e-v0I9MS8Xh7MdWEzW0"

# ID владельца (ВАШ ID)
OWNER_ID = 8050595279

# Состояния
MAIN_MENU, LINK, REASON, DESCRIPTION = range(4)

# ==================== БАЗА ДАННЫХ ====================
class Database:
    def __init__(self):
        self.data_dir = "data"
        os.makedirs(self.data_dir, exist_ok=True)
        
        self.reports_file = os.path.join(self.data_dir, "reports.json")
        self.admins_file = os.path.join(self.data_dir, "admins.json")
        self.users_file = os.path.join(self.data_dir, "users.json")
        
        self.reports = self.load_json(self.reports_file)
        self.admins = self.load_json(self.admins_file)
        self.users = self.load_json(self.users_file)
        
        # Автоматически добавляем владельца
        self.init_owner()
    
    def load_json(self, filename: str) -> Dict:
        if os.path.exists(filename):
            try:
                with open(filename, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except:
                return {}
        return {}
    
    def save_json(self, data: Dict, filename: str):
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    
    def init_owner(self):
        """Инициализация владельца системы"""
        if str(OWNER_ID) not in self.admins:
            self.admins[str(OWNER_ID)] = {
                "user_id": OWNER_ID,
                "username": "@aurieza",
                "role": "owner",
                "display_name": "👑 Владелец системы",
                "added_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "permissions": ["all"],
                "is_active": True
            }
            self.save_admins()
            logger.info(f"✅ Владелец добавлен: ID {OWNER_ID}")
    
    def save_all(self):
        """Сохранение всех данных"""
        self.save_json(self.reports, self.reports_file)
        self.save_json(self.admins, self.admins_file)
        self.save_json(self.users, self.users_file)
    
    def save_reports(self):
        self.save_json(self.reports, self.reports_file)
    
    def save_admins(self):
        self.save_json(self.admins, self.admins_file)
    
    def save_users(self):
        self.save_json(self.users, self.users_file)
    
    def add_report(self, report_id: str, report_data: Dict):
        """Добавление жалобы"""
        self.reports[report_id] = report_data
        self.save_reports()
    
    def update_report(self, report_id: str, updates: Dict):
        """Обновление жалобы"""
        if report_id in self.reports:
            self.reports[report_id].update(updates)
            self.reports[report_id]['updated_at'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            self.save_reports()
    
    def add_user(self, user_id: int, username: str):
        """Добавление/обновление пользователя"""
        user_key = str(user_id)
        if user_key not in self.users:
            self.users[user_key] = {
                "user_id": user_id,
                "username": username,
                "reports_count": 0,
                "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "last_active": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }
        else:
            self.users[user_key]["last_active"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            if username:
                self.users[user_key]["username"] = username
        
        self.users[user_key]["reports_count"] = len(
            [r for r in self.reports.values() if r.get("user_id") == user_id]
        )
        self.save_users()
    
    def is_admin(self, user_id: int) -> bool:
        """Проверка администратора"""
        admin = self.admins.get(str(user_id), {})
        return admin.get("is_active", False)
    
    def get_admin_role(self, user_id: int) -> str:
        """Получение роли администратора"""
        admin = self.admins.get(str(user_id), {})
        return admin.get("role", "user")
    
    def get_admin_display_name(self, user_id: int) -> str:
        """Получение имени администратора"""
        admin = self.admins.get(str(user_id), {})
        return admin.get("display_name", f"ID {user_id}")
    
    def get_admin_permissions(self, user_id: int) -> List[str]:
        """Получение разрешений администратора"""
        admin = self.admins.get(str(user_id), {})
        return admin.get("permissions", [])
    
    def has_permission(self, user_id: int, permission: str) -> bool:
        """Проверка разрешения"""
        if not self.is_admin(user_id):
            return False
        
        permissions = self.get_admin_permissions(user_id)
        return "all" in permissions or permission in permissions
    
    def add_admin(self, new_admin_id: int, username: str, role: str, added_by: int) -> bool:
        """Добавление администратора"""
        if str(new_admin_id) in self.admins:
            return False
        
        role_permissions = {
            "owner": ["all"],
            "superadmin": ["view_reports", "process_reports", "manage_users", "view_stats"],
            "admin": ["view_reports", "process_reports", "view_stats"],
            "moderator": ["view_reports", "process_reports"],
            "support": ["view_reports"]
        }
        
        self.admins[str(new_admin_id)] = {
            "user_id": new_admin_id,
            "username": username,
            "role": role,
            "display_name": f"{role.capitalize()}",
            "added_by": added_by,
            "added_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "permissions": role_permissions.get(role, ["view_reports"]),
            "is_active": True
        }
        
        self.save_admins()
        return True
    
    def remove_admin(self, user_id: int, remover_id: int) -> bool:
        """Удаление администратора"""
        if not self.has_permission(remover_id, "manage_users"):
            return False
        
        admin = self.admins.get(str(user_id), {})
        if admin.get("role") == "owner":
            return False
        
        if str(user_id) in self.admins:
            del self.admins[str(user_id)]
            self.save_admins()
            return True
        
        return False
    
    def get_pending_reports(self) -> List[Dict]:
        """Получение ожидающих жалоб"""
        return [r for r in self.reports.values() if r.get("status") == "pending"]
    
    def get_user_reports(self, user_id: int) -> List[Dict]:
        """Получение жалоб пользователя"""
        return [r for r in self.reports.values() if r.get("user_id") == user_id]
    
    def get_stats(self) -> Dict:
        """Получение статистики"""
        now = datetime.now()
        today = now.strftime("%Y-%m-%d")
        
        # Статистика по жалобам
        total_reports = len(self.reports)
        pending_reports = len(self.get_pending_reports())
        approved_reports = len([r for r in self.reports.values() if r.get("status") == "approved"])
        rejected_reports = len([r for r in self.reports.values() if r.get("status") == "rejected"])
        
        # Жалобы за сегодня
        today_reports = len([
            r for r in self.reports.values() 
            if r.get("created_at", "").startswith(today)
        ])
        
        # Распределение по статусам
        status_distribution = defaultdict(int)
        for report in self.reports.values():
            status = report.get("status", "unknown")
            status_distribution[status] += 1
        
        # Активность администраторов
        active_admins = len([a for a in self.admins.values() if a.get("is_active", False)])
        
        # Активные пользователи (за последние 7 дней)
        week_ago = (now - timedelta(days=7)).strftime("%Y-%m-%d")
        active_users = len([
            u for u in self.users.values() 
            if u.get("last_active", "") >= week_ago
        ])
        
        return {
            "total_reports": total_reports,
            "pending_reports": pending_reports,
            "approved_reports": approved_reports,
            "rejected_reports": rejected_reports,
            "today_reports": today_reports,
            "status_distribution": dict(status_distribution),
            "total_admins": len(self.admins),
            "active_admins": active_admins,
            "total_users": len(self.users),
            "active_users": active_users,
            "generated_at": now.strftime("%Y-%m-%d %H:%M:%S")
        }

# Инициализация базы данных
db = Database()

# ==================== КАТЕГОРИИ ЖАЛОБ ====================
REASONS = [
    {"id": "spam", "name": "📨 Спам и навязчивая реклама", "severity": "medium"},
    {"id": "violence", "name": "⚔️ Насилие и угрозы", "severity": "high"},
    {"id": "pornography", "name": "🔞 Порнография", "severity": "high"},
    {"id": "drugs", "name": "💊 Пропаганда наркотиков", "severity": "critical"},
    {"id": "fraud", "name": "🎭 Мошенничество", "severity": "high"},
    {"id": "terrorism", "name": "🚨 Терроризм", "severity": "critical"},
    {"id": "child_abuse", "name": "👶 Жестокость к детям", "severity": "critical"},
    {"id": "illegal_goods", "name": "🚫 Незаконные товары", "severity": "high"},
    {"id": "copyright", "name": "©️ Нарушение авторских прав", "severity": "medium"},
    {"id": "personal_dislike", "name": "👎 Не нравится контент", "severity": "low"},
    {"id": "remove_request", "name": "🗑️ Запрос на удаление", "severity": "low"},
    {"id": "personal_data", "name": "📱 Персональные данные", "severity": "high"}
]

# ==================== ОСНОВНЫЕ КОМАНДЫ ====================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /start"""
    user = update.effective_user
    
    # Добавляем пользователя в базу
    db.add_user(user.id, user.username)
    
    text = """
🏛️ *Государственная система модерации контента*

*Официальный бот для подачи жалоб на контент в Telegram*

📋 *Доступные функции:*
• 📨 Подача жалоб на нарушающий контент
• 📊 Проверка статуса ваших жалоб
• 🛡️ Административная панель (для админов)
• 📈 Статистика системы

⚖️ *Правовая основа:*
• Федеральный закон №149-ФЗ «Об информации»
• Федеральный закон №436-ФЗ «О защите детей»

👇 *Выберите действие:*
"""
    
    buttons = [
        [InlineKeyboardButton("📨 Подать жалобу", callback_data="submit_report")],
        [InlineKeyboardButton("📊 Статус моих жалоб", callback_data="my_reports")],
        [InlineKeyboardButton("📈 Статистика системы", callback_data="system_stats")],
        [InlineKeyboardButton("❓ Помощь", callback_data="help")]
    ]
    
    # Добавляем админ-панель если пользователь админ
    if db.is_admin(user.id):
        role = db.get_admin_role(user.id)
        display_name = db.get_admin_display_name(user.id)
        
        text += f"\n*👮‍♂️ Вы авторизованы как:* {display_name} ({role})\n"
        buttons.append([InlineKeyboardButton("🛡️ Админ-панель", callback_data="admin_panel")])
    
    reply_markup = InlineKeyboardMarkup(buttons)
    
    if update.callback_query:
        await update.callback_query.edit_message_text(text, reply_markup=reply_markup, parse_mode="Markdown")
    else:
        await update.message.reply_text(text, reply_markup=reply_markup, parse_mode="Markdown")
    
    return MAIN_MENU

async def my_reports(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показать жалобы пользователя"""
    user = update.effective_user
    user_reports = db.get_user_reports(user.id)
    
    if not user_reports:
        text = "📭 *У вас пока нет жалоб*\n\nНажмите '📨 Подать жалобу' чтобы создать первую жалобу."
        
        buttons = [
            [InlineKeyboardButton("📨 Подать жалобу", callback_data="submit_report")],
            [InlineKeyboardButton("🏠 Главное меню", callback_data="main_menu")]
        ]
        reply_markup = InlineKeyboardMarkup(buttons)
        
        if update.callback_query:
            await update.callback_query.edit_message_text(text, reply_markup=reply_markup, parse_mode="Markdown")
        else:
            await update.message.reply_text(text, reply_markup=reply_markup, parse_mode="Markdown")
        return
    
    # Группируем по статусам
    reports_by_status = defaultdict(list)
    for report in user_reports:
        status = report.get("status", "unknown")
        reports_by_status[status].append(report)
    
    text = "📋 *ВАШИ ЖАЛОБЫ*\n\n"
    
    # Показываем по статусам
    status_names = {
        "pending": "⏳ Ожидают рассмотрения",
        "approved": "✅ Принятые",
        "rejected": "❌ Отклоненные",
        "processing": "🔄 В обработке"
    }
    
    for status, reports in reports_by_status.items():
        status_text = status_names.get(status, status)
        text += f"*{status_text}:* {len(reports)} жалоб\n"
        
        # Показываем последние 3 жалобы для каждого статуса
        for report in reports[:3]:
            report_id_short = report['id'][-8:] if 'id' in report else "N/A"
            created_date = report.get('created_at', 'N/A')[:10]
            text += f"  • #{report_id_short} от {created_date}\n"
        
        if len(reports) > 3:
            text += f"  ... и еще {len(reports) - 3}\n"
        text += "\n"
    
    text += "\n*Для детальной информации по конкретной жалобе обратитесь в поддержку*"
    
    buttons = [
        [InlineKeyboardButton("📨 Новая жалоба", callback_data="submit_report")],
        [InlineKeyboardButton("📊 Общая статистика", callback_data="system_stats")],
        [InlineKeyboardButton("🏠 Главное меню", callback_data="main_menu")]
    ]
    reply_markup = InlineKeyboardMarkup(buttons)
    
    if update.callback_query:
        await update.callback_query.edit_message_text(text, reply_markup=reply_markup, parse_mode="Markdown")
    else:
        await update.message.reply_text(text, reply_markup=reply_markup, parse_mode="Markdown")

async def system_stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показать статистику системы"""
    stats = db.get_stats()
    
    text = f"""
📊 *СТАТИСТИКА СИСТЕМЫ*

*Общая статистика:*
• 📨 Всего жалоб: {stats['total_reports']}
• ⏳ Ожидают: {stats['pending_reports']}
• ✅ Принято: {stats['approved_reports']}
• ❌ Отклонено: {stats['rejected_reports']}
• 📅 За сегодня: {stats['today_reports']}

*Пользователи:*
• 👥 Всего пользователей: {stats['total_users']}
• 🟢 Активных (7 дней): {stats['active_users']}

*Администраторы:*
• 👮‍♂️ Всего админов: {stats['total_admins']}
• 🟢 Активных: {stats['active_admins']}

*Статусы жалоб:*
"""
    
    # Добавляем распределение по статусам
    for status, count in stats['status_distribution'].items():
        status_icons = {
            "pending": "⏳",
            "approved": "✅",
            "rejected": "❌",
            "processing": "🔄"
        }
        icon = status_icons.get(status, "📄")
        text += f"{icon} {status}: {count}\n"
    
    text += f"\n*📅 Данные обновлены:* {stats['generated_at']}"
    
    buttons = [
        [InlineKeyboardButton("📋 Мои жалобы", callback_data="my_reports")],
        [InlineKeyboardButton("🏠 Главное меню", callback_data="main_menu")]
    ]
    
    # Если админ - добавляем кнопку детальной статистики
    if update.effective_user and db.is_admin(update.effective_user.id):
        buttons.append([InlineKeyboardButton("📈 Детальная статистика", callback_data="admin_stats")])
    
    reply_markup = InlineKeyboardMarkup(buttons)
    
    if update.callback_query:
        await update.callback_query.edit_message_text(text, reply_markup=reply_markup, parse_mode="Markdown")
    else:
        await update.message.reply_text(text, reply_markup=reply_markup, parse_mode="Markdown")

async def submit_report_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Начало подачи жалобы"""
    text = """
📋 *ПОДАЧА ОФИЦИАЛЬНОЙ ЖАЛОБЫ*

🔗 *Отправьте ссылку в формате:*
• @username (минимум 5 символов)
• t.me/username
• https://t.me/username

⚠️ *Примеры правильных ссылок:*
• @telegram
• t.me/telegram  
• https://t.me/telegram

👇 *Отправьте ссылку на нарушающий контент:*
"""
    
    if update.callback_query:
        await update.callback_query.edit_message_text(text, parse_mode="Markdown")
    else:
        await update.message.reply_text(text, parse_mode="Markdown")
    
    return LINK

async def handle_link(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка ссылки"""
    link = update.message.text.strip()
    
    # Валидация ссылки
    pattern = r'^(?:@[A-Za-z0-9_]{5,}|(?:https?://)?t\.me/[A-Za-z0-9_]{5,})$'
    
    if not re.match(pattern, link):
        await update.message.reply_text(
            "❌ *Неверный формат ссылки!*\n\n"
            "*Требования:*\n"
            "• Минимум 5 символов после @ или t.me/\n"
            "• Только латинские буквы, цифры и _\n"
            "• Без пробелов и специальных символов\n\n"
            "👇 *Повторите ввод:*",
            parse_mode="Markdown"
        )
        return LINK
    
    # Проверяем лимит активных жалоб (максимум 3)
    user = update.effective_user
    user_pending_reports = len([
        r for r in db.get_user_reports(user.id) 
        if r.get("status") == "pending"
    ])
    
    if user_pending_reports >= 3:
        await update.message.reply_text(
            "⚠️ *Превышен лимит активных жалоб*\n\n"
            f"У вас уже {user_pending_reports} ожидающих рассмотрения жалоб.\n"
            "Дождитесь их обработки перед подачей новых.\n\n"
            "*Среднее время обработки:* 24-48 часов",
            parse_mode="Markdown"
        )
        return ConversationHandler.END
    
    context.user_data['link'] = link
    
    # Показываем выбор причины
    buttons = []
    for reason in REASONS:
        buttons.append([InlineKeyboardButton(reason['name'], callback_data=f"reason_{reason['id']}")])
    
    buttons.append([InlineKeyboardButton("❌ Отмена", callback_data="cancel")])
    
    reply_markup = InlineKeyboardMarkup(buttons)
    
    await update.message.reply_text(
        "✅ *Ссылка принята!*\n\n"
        "👇 *Выберите причину жалобы:*",
        reply_markup=reply_markup,
        parse_mode="Markdown"
    )
    
    return REASON

async def handle_reason(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка выбора причины"""
    query = update.callback_query
    await query.answer()
    
    if query.data == "cancel":
        await query.edit_message_text("❌ *Жалоба отменена*", parse_mode="Markdown")
        return ConversationHandler.END
    
    reason_id = query.data.replace("reason_", "")
    
    # Находим выбранную причину
    selected_reason = None
    for reason in REASONS:
        if reason['id'] == reason_id:
            selected_reason = reason
            break
    
    if not selected_reason:
        await query.edit_message_text("❌ *Ошибка выбора причины*", parse_mode="Markdown")
        return ConversationHandler.END
    
    context.user_data['reason'] = selected_reason
    
    await query.edit_message_text(
        f"📝 *Причина: {selected_reason['name']}*\n"
        f"⚠️ *Уровень серьезности: {selected_reason['severity'].upper()}*\n\n"
        "👇 *Опишите подробно нарушение:*\n\n"
        "*Что указать:*\n"
        "• Конкретное содержание нарушения\n"
        "• Дата и время публикации (если известно)\n"
        "• Дополнительные детали и доказательства\n\n"
        "*Требования:*\n"
        "• Минимум: 20 символов\n"
        "• Максимум: 1000 символов\n"
        "• Без оскорблений и ненормативной лексики\n\n"
        "*Введите описание:*",
        parse_mode="Markdown"
    )
    
    return DESCRIPTION

async def handle_description(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка описания"""
    description = update.message.text.strip()
    
    if len(description) > 1000:
        await update.message.reply_text(
            "❌ *Слишком длинное описание!*\n"
            f"Текущая длина: {len(description)} символов\n"
            "Максимально допустимо: 1000 символов\n\n"
            "Сократите описание и отправьте снова:",
            parse_mode="Markdown"
        )
        return DESCRIPTION
    
    if len(description) < 20:
        await update.message.reply_text(
            "❌ *Слишком короткое описание!*\n"
            f"Текущая длина: {len(description)} символов\n"
            "Требуется минимум: 20 символов\n\n"
            "Опишите нарушение подробнее и отправьте снова:",
            parse_mode="Markdown"
        )
        return DESCRIPTION
    
    user = update.effective_user
    link = context.user_data['link']
    reason = context.user_data['reason']
    
    # Создаем ID жалобы
    report_id = f"REP-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
    
    # Сохраняем жалобу
    report_data = {
        "id": report_id,
        "user_id": user.id,
        "username": user.username,
        "link": link,
        "reason": reason['name'],
        "reason_id": reason['id'],
        "severity": reason['severity'],
        "description": description,
        "status": "pending",
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }
    
    db.add_report(report_id, report_data)
    db.add_user(user.id, user.username)  # Обновляем активность пользователя
    
    # Уведомляем администраторов
    await notify_admins(context.bot, report_data)
    
    await update.message.reply_text(
        f"✅ *ЖАЛОБА #{report_id} ОТПРАВЛЕНА!*\n\n"
        f"📋 *Детали жалобы:*\n"
        f"• 🔢 Номер: `{report_id}`\n"
        f"• 📅 Дата: {report_data['created_at']}\n"
        f"• 📌 Причина: {reason['name']}\n"
        f"• ⚠️ Уровень: {reason['severity'].upper()}\n\n"
        f"⏱️ *Срок рассмотрения:*\n"
        f"• Критические: до 24 часов\n"
        f"• Обычные: 24-48 часов\n\n"
        f"📞 *Поддержка:* @aurieza\n\n"
        f"*Вы получите уведомление о результате рассмотрения*",
        parse_mode="Markdown"
    )
    
    # Очищаем данные
    context.user_data.clear()
    
    return ConversationHandler.END

async def notify_admins(bot, report):
    """Уведомление администраторов о новой жалобе"""
    for admin_id_str in db.admins:
        try:
            admin_id = int(admin_id_str)
            admin_data = db.admins[admin_id_str]
            
            if not admin_data.get("is_active", True):
                continue
            
            severity_icons = {
                "critical": "🔴",
                "high": "🟠",
                "medium": "🟡",
                "low": "🟢"
            }
            
            text = f"""
🚨 *НОВАЯ ЖАЛОБА #{report['id']}*

{severity_icons.get(report['severity'], '⚪')} *Уровень:* {report['severity'].upper()}
📌 *Причина:* {report['reason']}
👤 *От:* @{report.get('username', 'без username')}
🔗 *Ссылка:* `{report['link']}`
📅 *Дата:* {report['created_at']}

📝 *Описание:*
{report['description'][:200]}...{' (полный текст в базе)' if len(report['description']) > 200 else ''}
"""
            
            # Кнопки для администратора
            keyboard = [
                [
                    InlineKeyboardButton("✅ Принять", callback_data=f"approve_{report['id']}"),
                    InlineKeyboardButton("❌ Отклонить", callback_data=f"reject_{report['id']}")
                ],
                [
                    InlineKeyboardButton("📝 Ответить", callback_data=f"reply_{report['id']}"),
                    InlineKeyboardButton("⏭️ Пропустить", callback_data="skip_report")
                ]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await bot.send_message(
                chat_id=admin_id,
                text=text,
                reply_markup=reply_markup,
                parse_mode="Markdown"
            )
            
        except Exception as e:
            logger.error(f"Не удалось уведомить администратора {admin_id_str}: {e}")

# ==================== АДМИН-ПАНЕЛЬ ====================
async def admin_panel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Админ-панель"""
    user = update.effective_user
    
    if not db.is_admin(user.id):
        await update.message.reply_text("❌ *Доступ запрещен!*", parse_mode="Markdown")
        return
    
    # Статистика
    stats = db.get_stats()
    
    text = f"""
🛡️ *АДМИНИСТРАТИВНАЯ ПАНЕЛЬ*

👤 *Администратор:* {db.get_admin_display_name(user.id)}
🎭 *Роль:* {db.get_admin_role(user.id).upper()}
🔢 *ID сессии:* {datetime.now().strftime('%H%M%S')}

📊 *ОПЕРАТИВНАЯ СТАТИСТИКА:*
• 📨 Всего жалоб: {stats['total_reports']}
• ⏳ Ожидают: {stats['pending_reports']}
• ✅ Принято: {stats['approved_reports']}
• ❌ Отклонено: {stats['rejected_reports']}
• 👮‍♂️ Активных админов: {stats['active_admins']}

👇 *Выберите раздел:*
"""
    
    buttons = []
    
    # Основные функции
    buttons.append([
        InlineKeyboardButton("📋 Ожидающие жалобы", callback_data="admin_pending"),
        InlineKeyboardButton("📈 Статистика", callback_data="admin_stats")
    ])
    
    # Управление контентом
    buttons.append([
        InlineKeyboardButton("📁 Архив жалоб", callback_data="admin_archive"),
        InlineKeyboardButton("🚫 Блокировки", callback_data="admin_bans")
    ])
    
    # Управление пользователями
    if db.has_permission(user.id, "manage_users"):
        buttons.append([
            InlineKeyboardButton("👥 Управление пользователями", callback_data="admin_users")
        ])
    
    # Управление персоналом (только для владельца и суперадмина)
    if db.has_permission(user.id, "manage_users"):
        buttons.append([
            InlineKeyboardButton("👮‍♂️ Управление админами", callback_data="admin_manage"),
            InlineKeyboardButton("⚙️ Настройки", callback_data="admin_settings")
        ])
    
    # Навигация
    buttons.append([
        InlineKeyboardButton("🏠 Главное меню", callback_data="main_menu"),
        InlineKeyboardButton("❌ Закрыть", callback_data="close_panel")
    ])
    
    reply_markup = InlineKeyboardMarkup(buttons)
    
    if update.callback_query:
        await update.callback_query.edit_message_text(text, reply_markup=reply_markup, parse_mode="Markdown")
    else:
        await update.message.reply_text(text, reply_markup=reply_markup, parse_mode="Markdown")

async def admin_pending_reports(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Просмотр ожидающих жалоб"""
    query = update.callback_query
    await query.answer()
    
    if not db.is_admin(update.effective_user.id):
        await query.answer("❌ Недостаточно прав")
        return
    
    pending_reports = db.get_pending_reports()
    
    if not pending_reports:
        await query.edit_message_text(
            "📭 *Нет ожидающих жалоб*\n\n"
            "Все обращения обработаны. Система работает в штатном режиме.",
            parse_mode="Markdown"
        )
        return
    
    # Сохраняем список отчетов для навигации
    context.user_data['admin_reports'] = pending_reports
    context.user_data['current_report'] = 0
    
    # Показываем первую жалобу
    await show_report_to_admin(update, context, pending_reports[0])

async def show_report_to_admin(update: Update, context: ContextTypes.DEFAULT_TYPE, report):
    """Показ жалобы администратору"""
    query = update.callback_query
    
    # Определяем иконку серьезности
    severity_icons = {
        "critical": "🔴",
        "high": "🟠", 
        "medium": "🟡",
        "low": "🟢"
    }
    
    text = f"""
{severity_icons.get(report.get('severity', 'medium'), '⚪')} *ЖАЛОБА #{report['id']}*

📌 *Причина:* {report['reason']}
⚠️ *Уровень серьезности:* {report.get('severity', 'medium').upper()}
📅 *Дата подачи:* {report['created_at']}

🔗 *Ресурс:* `{report['link']}`
👤 *Заявитель:* @{report.get('username', 'без username')} (ID: {report['user_id']})

📝 *ОПИСАНИЕ:*
{report['description']}

👇 *Доступные действия:*
"""
    
    current_idx = context.user_data.get('current_report', 0)
    total_reports = len(context.user_data.get('admin_reports', []))
    
    # Кнопки действий
    buttons = []
    
    # Основные действия
    action_row = [
        InlineKeyboardButton("✅ Принять", callback_data=f"approve_{report['id']}"),
        InlineKeyboardButton("❌ Отклонить", callback_data=f"reject_{report['id']}")
    ]
    
    if report.get('severity') in ["critical", "high"]:
        action_row.append(InlineKeyboardButton("🚫 Бан автора", callback_data=f"ban_{report['user_id']}"))
    
    buttons.append(action_row)
    
    # Дополнительные действия
    buttons.append([
        InlineKeyboardButton("📝 Ответить заявителю", callback_data=f"reply_{report['id']}"),
        InlineKeyboardButton("🔍 Детали", callback_data=f"details_{report['id']}")
    ])
    
    # Навигация
    buttons.append([
        InlineKeyboardButton("◀️", callback_data="admin_prev"),
        InlineKeyboardButton(f"{current_idx + 1}/{total_reports}", callback_data="page_info"),
        InlineKeyboardButton("▶️", callback_data="admin_next")
    ])
    
    # Управление
    buttons.append([
        InlineKeyboardButton("🛡️ В панель", callback_data="admin_panel"),
        InlineKeyboardButton("⏭️ Пропустить", callback_data="admin_skip")
    ])
    
    reply_markup = InlineKeyboardMarkup(buttons)
    await query.edit_message_text(text, reply_markup=reply_markup, parse_mode="Markdown")

async def handle_admin_action(update: Update, context: ContextTypes.DEFAULT_TYPE, action: str):
    """Обработка действий администратора"""
    query = update.callback_query
    await query.answer()
    
    user = update.effective_user
    if not db.is_admin(user.id):
        await query.answer("❌ Недостаточно прав")
        return
    
    if action == "approve":
        report_id = query.data.replace("approve_", "")
        status = "approved"
        message = "✅ *ЖАЛОБА ПРИНЯТА*"
        admin_action = "принята администратором"
    else:
        report_id = query.data.replace("reject_", "")
        status = "rejected"
        message = "❌ *ЖАЛОБА ОТКЛОНЕНА*"
        admin_action = "отклонена администратором"
    
    # Обновляем статус жалобы
    if report_id in db.reports:
        db.update_report(report_id, {
            "status": status,
            "processed_by": user.id,
            "processed_by_name": db.get_admin_display_name(user.id),
            "processed_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "admin_comment": admin_action
        })
        
        # Уведомляем пользователя
        report = db.reports[report_id]
        try:
            await context.bot.send_message(
                chat_id=report['user_id'],
                text=f"""
📢 *ОБНОВЛЕНИЕ ПО ВАШЕЙ ЖАЛОБЕ #{report_id}*

*Статус:* {message}
*Администратор:* {db.get_admin_display_name(user.id)}
*Дата решения:* {datetime.now().strftime('%d.%m.%Y %H:%M')}

📞 *Вопросы и обжалование:* @aurieza
""",
                parse_mode="Markdown"
            )
        except Exception as e:
            logger.error(f"Не удалось уведомить пользователя {report['user_id']}: {e}")
        
        # Обновляем список отчетов
        if 'admin_reports' in context.user_data:
            context.user_data['admin_reports'] = [
                r for r in context.user_data['admin_reports'] 
                if r['id'] != report_id
            ]
        
        # Если остались отчеты, показываем следующий
        if context.user_data.get('admin_reports'):
            next_idx = min(context.user_data.get('current_report', 0), 
                         len(context.user_data['admin_reports']) - 1)
            context.user_data['current_report'] = next_idx
            next_report = context.user_data['admin_reports'][next_idx]
            
            await show_report_to_admin(update, context, next_report)
        else:
            await query.edit_message_text(
                f"{message}\n\n"
                "📭 *Больше нет ожидающих жалоб*",
                parse_mode="Markdown"
            )
    else:
        await query.edit_message_text(
            "❌ *Жалоба не найдена*\n\n"
            "Возможно, она уже была обработана другим администратором.",
            parse_mode="Markdown"
        )

async def admin_stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Детальная статистика для администраторов"""
    query = update.callback_query
    await query.answer()
    
    if not db.is_admin(update.effective_user.id):
        await query.answer("❌ Недостаточно прав")
        return
    
    stats = db.get_stats()
    
    text = f"""
📈 *ДЕТАЛЬНАЯ СТАТИСТИКА СИСТЕМЫ*

*📊 ОБЩАЯ СТАТИСТИКА:*
• 📨 Всего обращений: {stats['total_reports']}
• ⏳ Ожидают рассмотрения: {stats['pending_reports']}
• ✅ Принято: {stats['approved_reports']}
• ❌ Отклонено: {stats['rejected_reports']}
• 📅 За сегодня: {stats['today_reports']}

*👥 ПОЛЬЗОВАТЕЛИ:*
• Всего пользователей: {stats['total_users']}
• Активных (7 дней): {stats['active_users']}

*👮‍♂️ АДМИНИСТРАТОРЫ:*
• Всего админов: {stats['total_admins']}
• Активных: {stats['active_admins']}

*📋 РАСПРЕДЕЛЕНИЕ ПО СТАТУСАМ:*
"""
    
    # Распределение по статусам
    status_icons = {
        "pending": "⏳",
        "approved": "✅", 
        "rejected": "❌",
        "processing": "🔄"
    }
    
    for status, count in stats['status_distribution'].items():
        icon = status_icons.get(status, "📄")
        percentage = (count / stats['total_reports'] * 100) if stats['total_reports'] > 0 else 0
        text += f"{icon} {status}: {count} ({percentage:.1f}%)\n"
    
    # Распределение по серьезности (если есть данные)
    severity_counts = defaultdict(int)
    for report in db.reports.values():
        severity = report.get('severity', 'unknown')
        severity_counts[severity] += 1
    
    if severity_counts:
        text += "\n*⚠️ РАСПРЕДЕЛЕНИЕ ПО СЕРЬЕЗНОСТИ:*\n"
        severity_icons = {"critical": "🔴", "high": "🟠", "medium": "🟡", "low": "🟢"}
        for severity in ["critical", "high", "medium", "low"]:
            if severity in severity_counts:
                icon = severity_icons.get(severity, "⚪")
                count = severity_counts[severity]
                percentage = (count / stats['total_reports'] * 100) if stats['total_reports'] > 0 else 0
                text += f"{icon} {severity}: {count} ({percentage:.1f}%)\n"
    
    text += f"\n*📅 ДАННЫЕ ОБНОВЛЕНЫ:* {stats['generated_at']}"
    
    buttons = [
        [InlineKeyboardButton("🔄 Обновить", callback_data="admin_stats")],
        [InlineKeyboardButton("🛡️ В панель", callback_data="admin_panel")],
        [InlineKeyboardButton("🏠 Главное меню", callback_data="main_menu")]
    ]
    
    reply_markup = InlineKeyboardMarkup(buttons)
    await query.edit_message_text(text, reply_markup=reply_markup, parse_mode="Markdown")

async def admin_manage(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Управление администраторами"""
    query = update.callback_query
    await query.answer()
    
    user = update.effective_user
    
    if not db.has_permission(user.id, "manage_users"):
        await query.answer("❌ Недостаточно прав")
        return
    
    # Список администраторов
    admins_list = list(db.admins.values())
    
    text = f"""
👮‍♂️ *УПРАВЛЕНИЕ АДМИНИСТРАТОРАМИ*

*Всего администраторов:* {len(admins_list)}

*📋 СПИСОК АДМИНИСТРАТОРОВ:*
"""
    
    for admin in admins_list:
        status = "🟢" if admin.get("is_active", True) else "🔴"
        role_icons = {
            "owner": "👑",
            "superadmin": "⭐",
            "admin": "👨‍💼",
            "moderator": "👮‍♂️",
            "support": "🛠️"
        }
        role_icon = role_icons.get(admin.get("role", ""), "👤")
        
        text += f"\n{status} {role_icon} *{admin.get('display_name', 'Админ')}*\n"
        text += f"  👤 ID: `{admin.get('user_id', 'N/A')}`\n"
        text += f"  🎭 Роль: {admin.get('role', 'unknown')}\n"
        text += f"  📅 Добавлен: {admin.get('added_at', 'N/A')[:10]}\n"
    
    text += "\n👇 *Выберите действие:*"
    
    buttons = [
        [
            InlineKeyboardButton("➕ Добавить админа", callback_data="add_admin"),
            InlineKeyboardButton("➖ Удалить админа", callback_data="remove_admin")
        ],
        [
            InlineKeyboardButton("🔄 Обновить список", callback_data="admin_manage"),
            InlineKeyboardButton("🛡️ В панель", callback_data="admin_panel")
        ]
    ]
    
    reply_markup = InlineKeyboardMarkup(buttons)
    await query.edit_message_text(text, reply_markup=reply_markup, parse_mode="Markdown")

# ==================== ОБРАБОТЧИКИ CALLBACK ====================
async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка всех callback запросов"""
    query = update.callback_query
    data = query.data
    
    try:
        # Главное меню
        if data == "main_menu":
            await start(update, context)
        
        # Жалобы пользователя
        elif data == "my_reports":
            await my_reports(update, context)
        
        # Статистика системы
        elif data == "system_stats":
            await system_stats(update, context)
        
        # Подача жалобы
        elif data == "submit_report":
            await submit_report_start(update, context)
        
        # Админ-панель
        elif data == "admin_panel":
            await admin_panel(update, context)
        
        # Ожидающие жалобы
        elif data == "admin_pending":
            await admin_pending_reports(update, context)
        
        # Статистика админа
        elif data == "admin_stats":
            await admin_stats(update, context)
        
        # Управление админами
        elif data == "admin_manage":
            await admin_manage(update, context)
        
        # Навигация по отчетам
        elif data == "admin_next":
            await navigate_reports(update, context, "next")
        elif data == "admin_prev":
            await navigate_reports(update, context, "prev")
        
        # Действия с жалобами
        elif data.startswith("approve_"):
            await handle_admin_action(update, context, "approve")
        elif data.startswith("reject_"):
            await handle_admin_action(update, context, "reject")
        
        # Помощь
        elif data == "help":
            await show_help(update, context)
        
        # Закрыть панель
        elif data == "close_panel":
            await query.edit_message_text(
                "❌ *Панель закрыта*\n\nИспользуйте /start для продолжения",
                parse_mode="Markdown"
            )
        
        # Отмена
        elif data == "cancel":
            await query.edit_message_text(
                "❌ *Действие отменено*\n\nИспользуйте /start для продолжения",
                parse_mode="Markdown"
            )
            return ConversationHandler.END
        
        else:
            await query.answer(f"📋 Команда: {data}")
            
    except Exception as e:
        logger.error(f"Ошибка в callback: {e}")
        await query.answer("⚠️ Ошибка обработки")

async def navigate_reports(update: Update, context: ContextTypes.DEFAULT_TYPE, direction: str):
    """Навигация по жалобам"""
    query = update.callback_query
    await query.answer()
    
    if 'admin_reports' not in context.user_data:
        return
    
    reports = context.user_data['admin_reports']
    current = context.user_data.get('current_report', 0)
    
    if direction == "next":
        current = (current + 1) % len(reports)
    else:
        current = (current - 1) % len(reports)
    
    context.user_data['current_report'] = current
    await show_report_to_admin(update, context, reports[current])

async def show_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показать помощь"""
    text = """
❓ *ПОМОЩЬ И ИНСТРУКЦИИ*

📋 *КАК ПОДАТЬ ЖАЛОБУ:*
1. Нажмите "📨 Подать жалобу"
2. Отправьте ссылку на канал/чат
3. Выберите причину нарушения
4. Подробно опишите ситуацию
5. Подтвердите отправку

⚖️ *КАТЕГОРИИ НАРУШЕНИЙ:*
• 🔴 *Критические:* наркотики, терроризм, жестокость к детям
• 🟠 *Серьезные:* насилие, мошенничество, персональные данные
• 🟡 *Средние:* спам, авторские права
• 🟢 *Низкие:* личные предпочтения, запросы на удаление

⏱️ *СРОКИ РАССМОТРЕНИЯ:*
• 🔴 Критические: до 24 часов
• 🟠 Серьезные: 24-48 часов
• 🟡 Средние: 48-72 часа
• 🟢 Низкие: до 7 дней

📊 *СТАТУС ЖАЛОБ:*
• ⏳ *Ожидает* - жалоба в очереди
• 🔄 *В обработке* - рассматривается
• ✅ *Принята* - меры приняты
• ❌ *Отклонена* - недостаточно оснований

📞 *ПОДДЕРЖКА:*
• По всем вопросам: @aurieza
• Время ответа: до 24 часов
• Работаем круглосуточно

⚠️ *ВАЖНО:*
• Предоставляйте достоверную информацию
• За ложные жалобы может быть ограничен доступ
• Все жалобы рассматриваются анонимно
"""
    
    buttons = [
        [InlineKeyboardButton("📨 Подать жалобу", callback_data="submit_report")],
        [InlineKeyboardButton("📊 Мои жалобы", callback_data="my_reports")],
        [InlineKeyboardButton("🏠 Главное меню", callback_data="main_menu")]
    ]
    reply_markup = InlineKeyboardMarkup(buttons)
    
    if update.callback_query:
        await update.callback_query.edit_message_text(text, reply_markup=reply_markup, parse_mode="Markdown")
    else:
        await update.message.reply_text(text, reply_markup=reply_markup, parse_mode="Markdown")

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Отмена"""
    await update.message.reply_text(
        "❌ *Действие отменено*\n\nИспользуйте /start для продолжения",
        parse_mode="Markdown"
    )
    return ConversationHandler.END

async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик ошибок"""
    logger.error(f"Ошибка: {context.error}", exc_info=context.error)
    
    if update and update.effective_chat:
        try:
            await update.effective_chat.send_message(
                "⚠️ *Произошла ошибка*\n\n"
                "Пожалуйста, попробуйте позже или используйте команду /start\n\n"
                "📞 *Поддержка:* @aurieza",
                parse_mode="Markdown"
            )
        except:
            pass

# ==================== ГЛАВНАЯ ФУНКЦИЯ ====================
def main():
    """Запуск бота"""
    print("=" * 60)
    print("🏛️  ГОСУДАРСТВЕННАЯ СИСТЕМА МОДЕРАЦИИ КОНТЕНТА")
    print("=" * 60)
    
    try:
        # Создаем приложение
        application = Application.builder().token(BOT_TOKEN).build()
        
        # Проверяем инициализацию
        print(f"\n✅ База данных инициализирована")
        print(f"👑 Владелец: ID {OWNER_ID}")
        print(f"📊 Отчетов в базе: {len(db.reports)}")
        print(f"👥 Пользователей: {len(db.users)}")
        print(f"👮‍♂️ Администраторов: {len(db.admins)}")
        
        # Добавляем обработчики команд
        application.add_handler(CommandHandler("start", start))
        application.add_handler(CommandHandler("admin", admin_panel))
        application.add_handler(CommandHandler("stats", system_stats))
        application.add_handler(CommandHandler("myreports", my_reports))
        application.add_handler(CommandHandler("help", show_help))
        
        # ConversationHandler для подачи жалоб
        conv_handler = ConversationHandler(
            entry_points=[
                CallbackQueryHandler(submit_report_start, pattern="^submit_report$")
            ],
            states={
                LINK: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_link)],
                REASON: [CallbackQueryHandler(handle_reason, pattern="^(reason_|cancel)")],
                DESCRIPTION: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_description)]
            },
            fallbacks=[CommandHandler("cancel", cancel)]
        )
        
        application.add_handler(conv_handler)
        
        # Обработчик callback запросов
        application.add_handler(CallbackQueryHandler(handle_callback))
        
        # Обработчик ошибок
        application.add_error_handler(error_handler)
        
        # Запуск бота
        print(f"\n🚀 Бот запускается...")
        print(f"🔗 Токен: {BOT_TOKEN[:10]}...")
        print(f"⏰ Время запуска: {datetime.now().strftime('%H:%M:%S')}")
        print("\n" + "=" * 60)
        print("✅ Бот готов к работе!")
        print("📱 Используйте /start для начала")
        print("=" * 60)
        
        application.run_polling(allowed_updates=Update.ALL_TYPES)
        
    except Exception as e:
        print(f"\n❌ КРИТИЧЕСКАЯ ОШИБКА ПРИ ЗАПУСКЕ: {e}")
        print("\n🔧 РЕШЕНИЕ ПРОБЛЕМ:")
        print("1. Проверьте токен бота")
        print("2. Установите библиотеку: pip install python-telegram-bot==20.3")
        print("3. Проверьте подключение к интернету")
        print("4. Убедитесь что бот не заблокирован")

if __name__ == "__main__":
    # Установите библиотеку: pip install python-telegram-bot==20.3
    main()