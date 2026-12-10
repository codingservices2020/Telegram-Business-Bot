"""Private Telegram forum storage for processed reports."""
import os
from html import escape
from telegram.error import BadRequest, Forbidden

from asyncio import Lock, to_thread
from firebase_db import load_customer_topic, save_customer_topic

_topic_lock = Lock()

def storage_group_id():
    raw = os.getenv("TELEGRAM_STORAGE_GROUP_ID", "").strip()
    if not raw.startswith("-100") or not raw[1:].isdigit():
        raise ValueError("Set TELEGRAM_STORAGE_GROUP_ID to the negative forum supergroup ID")
    return int(raw)

async def validate_storage_group(bot):
    group = await bot.get_chat(storage_group_id())
    if group.type != "supergroup" or not group.is_forum:
        raise RuntimeError("Storage group must be a supergroup with Topics enabled")
    if group.username:
        raise RuntimeError("Storage group must be private")
    member = await bot.get_chat_member(group.id, (await bot.get_me()).id)
    if member.status != "administrator" or not member.can_manage_topics:
        raise RuntimeError("Storage bot needs administrator access and Manage Topics permission")

async def get_customer_topic(bot, user_id, name):
    group_id = storage_group_id()
    async with _topic_lock:
        topic_id = await to_thread(load_customer_topic, group_id, user_id)
        if topic_id is not None:
            return topic_id
        suffix = f" ({user_id})"
        title = (str(name or "Customer").strip() or "Customer")[:128-len(suffix)] + suffix
        topic = await bot.create_forum_topic(chat_id=group_id, name=title)
        await to_thread(save_customer_topic, group_id, user_id, topic.message_thread_id, title)
        return topic.message_thread_id

async def store_report(bot, path, topic_id):
    with open(path, "rb") as stream:
        message = await bot.send_document(chat_id=storage_group_id(), message_thread_id=topic_id,
                                          document=stream, filename=os.path.basename(path),
                                          disable_notification=True, write_timeout=120)
    return {"file_id": message.document.file_id, "file_name": message.document.file_name,
            "channel_id": message.chat.id, "group_id": message.chat.id,
            "topic_id": topic_id, "message_id": message.message_id}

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
        return "\n".join(f"📄 File {i}: {escape(str(f.get('file_name', 'Report')))}" for i, f in enumerate(files, 1))
    links = details.get("links") or []
    return "\n".join(escape(str(link)) for link in links) if isinstance(links, list) and links else "No reports found."
