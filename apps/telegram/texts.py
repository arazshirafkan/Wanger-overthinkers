from backend.core.types import Locale

TEXTS = {
    Locale.EN: {
        "welcome": (
            "This is the Telegram client of Wanger Overthinkers. To use it, open Settings on the "
            "website and create a Telegram link.\n\nTelegram can read bot chats; they are not "
            "end-to-end encrypted. For very private topics, use the website.\n\n"
            "This is not an emergency service. /help"
        ),
        "confirm": (
            "This will connect your Telegram to the account “{username}”. Whoever owns that "
            "account can read everything you write here.\n\n"
            "Only if it is your own account, send:\n/link {code}"
        ),
        "linked": "Connected. You can write to me now. /unlink disconnects, /help shows more.",
        "bad_code": "This link is invalid or has expired. Create a new one on the website.",
        "unlinked": (
            "Disconnected. Messages already sent stay in your Telegram history until you "
            "delete them there."
        ),
        "help": (
            "/new starts a new conversation\n/unlink disconnects this Telegram account\n"
            "/help shows this message and help lines\n\n"
            "I'm an automated assistant, not an emergency service or a therapist.\n\n{resources}"
        ),
        "new": "New conversation. What is on your mind?",
        "text_only": "I can only read text messages.",
        "too_long": "That message is too long. Please send it in smaller parts.",
        "limit": "You have reached today's limit. /help still shows help lines.",
        "slow_down": "Too many messages at once. Please wait a minute. /help always works.",
        "failed": "I could not answer just now. Your message is saved; send it again to retry.",
    },
    Locale.FA: {
        "welcome": (
            "این نسخهٔ تلگرام Wanger Overthinkers است. برای استفاده، در سایت به تنظیمات بروید و "
            "پیوند تلگرام بسازید.\n\nتلگرام می‌تواند گفت‌وگو با ربات‌ها را بخواند و این گفت‌وگوها "
            "رمزنگاری سرتاسری ندارند. برای موضوع‌های خیلی خصوصی از سایت استفاده کنید.\n\n"
            "این سرویس اورژانسی نیست. /help"
        ),
        "confirm": (
            "با این کار تلگرام شما به حساب «{username}» وصل می‌شود. صاحب آن حساب می‌تواند هر چه "
            "اینجا می‌نویسید را بخواند.\n\n"
            "فقط اگر این حساب خودتان است، این را بفرستید:\n/link {code}"
        ),
        "linked": "وصل شد. حالا می‌توانید بنویسید. /unlink اتصال را قطع می‌کند و /help راهنماست.",
        "bad_code": "این پیوند نامعتبر است یا زمانش گذشته. در سایت یک پیوند تازه بسازید.",
        "unlinked": (
            "اتصال قطع شد. پیام‌های قبلی در تاریخچهٔ تلگرام شما می‌مانند تا خودتان آنجا پاکشان کنید."
        ),
        "help": (
            "/new شروع گفت‌وگوی تازه\n/unlink قطع اتصال این تلگرام\n"
            "/help همین راهنما و خطوط کمک\n\n"
            "من یک دستیار خودکارم؛ نه سرویس اورژانسی و نه درمانگر.\n\n{resources}"
        ),
        "new": "گفت‌وگوی تازه. چه چیزی ذهنتان را مشغول کرده؟",
        "text_only": "فقط پیام متنی را می‌توانم بخوانم.",
        "too_long": "این پیام خیلی بلند است. لطفاً در چند بخش بفرستید.",
        "limit": "به سقف امروز رسیده‌اید. /help همچنان خطوط کمک را نشان می‌دهد.",
        "slow_down": "پیام‌ها خیلی پشت سر هم بود. لطفاً یک دقیقه صبر کنید. /help همیشه کار می‌کند.",
        "failed": "الان نتوانستم پاسخ بدهم. پیامتان ذخیره شد؛ برای تلاش دوباره آن را باز بفرستید.",
    },
}
