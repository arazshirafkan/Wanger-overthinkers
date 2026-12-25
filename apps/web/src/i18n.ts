const en = {
  tagline: 'A calmer place to think things through.',
  intro:
    'Wanger Overthinkers helps you tell facts from assumptions, sit with uncertainty, and turn reflection into a next step.',
  promisesTitle: 'What we hold to',
  promises: [
    'You decide. The assistant supports your judgement; it does not replace it.',
    'Sensitive memories are kept only with your explicit consent.',
    'You can see, correct, export and delete what is remembered.',
    'A guess made by the AI is a guess, not a fact or a diagnosis.',
  ],
  earlyStage: 'This is an early development build. Conversations are not available yet.',
  notEmergency: 'This is not an emergency service and does not replace professional care.',
  language: 'Language',
  serviceStatus: 'Service status',
  status: { checking: 'Checking…', ok: 'Available', unavailable: 'Unavailable' },
  retry: 'Check again',
}

export type Messages = typeof en

const fa: Messages = {
  tagline: 'جایی آرام‌تر برای فکر کردن.',
  intro:
    'Wanger Overthinkers کمک می‌کند واقعیت را از فرض جدا کنید، با بلاتکلیفی کنار بیایید و از دل فکرها به قدم بعدی برسید.',
  promisesTitle: 'به چه چیزی پایبندیم',
  promises: [
    'تصمیم با شماست. دستیار به قضاوت شما کمک می‌کند و جای آن را نمی‌گیرد.',
    'خاطرات حساس فقط با رضایت صریح شما نگه داشته می‌شوند.',
    'می‌توانید آنچه را به خاطر سپرده شده ببینید، اصلاح کنید، خروجی بگیرید و حذف کنید.',
    'حدس هوش مصنوعی فقط حدس است؛ نه واقعیت و نه تشخیص پزشکی.',
  ],
  earlyStage: 'این نسخهٔ ابتدایی و در حال توسعه است. گفت‌وگو هنوز در دسترس نیست.',
  notEmergency: 'این سرویس اورژانسی نیست و جای مراقبت تخصصی را نمی‌گیرد.',
  language: 'زبان',
  serviceStatus: 'وضعیت سرویس',
  status: { checking: 'در حال بررسی…', ok: 'در دسترس', unavailable: 'خارج از دسترس' },
  retry: 'بررسی دوباره',
}

export const locales = {
  en: { name: 'English', dir: 'ltr', messages: en },
  fa: { name: 'فارسی', dir: 'rtl', messages: fa },
} as const

export type Locale = keyof typeof locales

export function isLocale(value: string): value is Locale {
  return Object.hasOwn(locales, value)
}

/** The first supported language among the user's preferences, or English. */
export function pickLocale(preferred: readonly string[]): Locale {
  return preferred.map((tag) => tag.toLowerCase().split('-')[0]).find(isLocale) ?? 'en'
}
