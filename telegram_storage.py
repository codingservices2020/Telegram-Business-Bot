"""Private Telegram channel storage for processed reports."""
import os
from html import escape
from telegram.error import BadRequest, Forbidden

def storage_channel_id():
    value = os.getenv("TELEGRAM_STORAGE_CHANNEL_ID", "").strip()

    if not value:
        raise RuntimeError(
            "TELEGRAM_STORAGE_CHANNEL_ID is missing. "
            "Please configure it in your .env file."
        )

    try:
        channel_id = int(value)
    except ValueError:
        raise RuntimeError(
            "Invalid TELEGRAM_STORAGE_CHANNEL_ID. "
            "Please enter a valid Telegram channel ID."
        )

    if not value.startswith("-100"):
        raise RuntimeError(
            "Invalid channel ID. "
            "Telegram channel IDs normally start with -100."
        )

    return channel_id

async def store_report(bot, path):
    with open(path, "rb") as stream:
        message = await bot.send_document(chat_id=storage_channel_id(), document=stream,
                                          filename=os.path.basename(path), write_timeout=120)
    return {"file_id": message.document.file_id, "file_name": message.document.file_name,
            "channel_id": message.chat.id, "message_id": message.message_id}

async def deliver_report(bot, user_id, item, business_connection_id=None):
    kwargs = {"chat_id": user_id, "document": item["file_id"]}
    if business_connection_id:
        try:
            return await bot.send_document(**kwargs, business_connection_id=business_connection_id)
        except (BadRequest, Forbidden):
            pass
    try:
        return await bot.send_document(**kwargs)
    except BadRequest:
        return await bot.copy_message(chat_id=user_id, from_chat_id=item["channel_id"],
                                      message_id=item["message_id"])

def describe_reports(details):
    files = details.get("files") or []
    if files:
        return "\n".join(f"📄 {i}. {escape(str(f.get('file_name', 'Report')))}" for i, f in enumerate(files, 1))
    links = details.get("links") or []
    return "\n".join(escape(str(link)) for link in links) if isinstance(links, list) and links else "No reports found."
