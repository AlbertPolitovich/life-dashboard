-- Повтор напоминания каждый месяц. Существующие строки остаются ежемесячными.
-- Новые напоминания из формы пишут false, если «Повторять ежемесячно» не отмечено.
-- Локально: docker exec -i life_dashboard_pg psql -U life -d life_dashboard < db/migrations/032_finance_reminder_repeat_monthly.sql
-- Прод не применять без явной просьбы.

ALTER TABLE finance_reminders
    ADD COLUMN IF NOT EXISTS repeat_monthly BOOLEAN NOT NULL DEFAULT true;
