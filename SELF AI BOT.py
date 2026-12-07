import discord
from discord.ext import commands
from groq import Groq
import asyncio
import time
from collections import defaultdict

TOKEN         = "USER_TOKEN"
GROQ_API_KEY  = "GROQ APİ KEY"

GROQ_MODEL    = "qwen/qwen3.8-27b" 

RATE_LIMIT_SECONDS = 0

# SADECE BU KANALDA ÇALIŞMASINI İSTEDİĞİN KANALIN ID'SİNİ YAZ
# (Birden fazla kanal eklemek istersen köşeli parantez içine virgülle ekleyebilirsin, örn: [123456789, 987654321])
IZIN_VERILEN_KANAL_ID =  "CHANNEL ID"

# ============================================

groq_client = Groq(api_key=GROQ_API_KEY)

client = commands.Bot(command_prefix=".", self_bot=True, intents=None)

SYSTEM_PROMPT = (
    "Sen bir kişisin, asla yapay zeka olduğunu söyleme. "
    "Sorulara kısa, doğal ve samimi cevaplar ver. "
    "Türkçe konuş. "
    "Her zaman görünür bir metin cevabı ver, boş bırakma."
)

last_reply_time = 0

channel_history = defaultdict(list)
MAX_HISTORY = 15

def ask_ai(question: str, image_url: str = None, history: list = None) -> str:
    try:
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        
        if history:
            messages.extend(history)

        if image_url:
            user_content = [
                {"type": "text", "text": question if question else "Bu görselde ne var?"},
                {"type": "image_url", "image_url": {"url": image_url}}
            ]
            messages.append({"role": "user", "content": user_content})
        else:
            messages.append({"role": "user", "content": question})

        response = groq_client.chat.completions.create(
            model=GROQ_MODEL,
            messages=messages,
            max_tokens=300,
            temperature=0.8,
        )
        
        content = response.choices[0].message.content
        if not content or not content.strip():
            return "Hmm, bir şey diyecektim ama kafam karıştı 😅"
        return content.strip()
        
    except Exception as e:
        print(f"[✗] Groq hatası: {e}")
        return "Bir hata oldu, tekrar sorar mısın?"

@client.event
async def on_ready():
    print(f"[✓] {client.user} olarak giriş yapıldı. Bot hazır!")

@client.event
async def on_message(message):
    global last_reply_time

    # 1. Kendi mesajlarını yoksay
    if message.author.id == client.user.id:
        return
    
    if message.channel.id != IZIN_VERILEN_KANAL_ID:
        return

    if client.user not in message.mentions and not (
        message.reference
        and isinstance(message.reference.resolved, discord.Message)
        and message.reference.resolved.author.id == client.user.id
    ):
        return

    current_time = time.time()
    if current_time - last_reply_time < RATE_LIMIT_SECONDS:
        return
    last_reply_time = current_time

    question = message.content
    for mention in message.mentions:
        question = question.replace(f"<@{mention.id}>", "")
        question = question.replace(f"<@!{mention.id}>", "")
    question = question.strip()

    if not question:
        question = "Selam, nasılsın?"

    image_url = None
    if message.attachments:
        for att in message.attachments:
            if att.content_type and att.content_type.startswith("image"):
                image_url = att.url
                break

    print(f"[i] {message.author} sordu: {question} | Görsel: {'Var' if image_url else 'Yok'}")

    channel_id = message.channel.id
    history = channel_history[channel_id]
    history_for_ai = history[-MAX_HISTORY:] if history else None

    try:
        async with message.channel.typing():
            answer = await asyncio.to_thread(ask_ai, question, image_url, history_for_ai)

        if not answer or not answer.strip():
            print("[!] AI boş cevap döndü.")
            return

        await message.reply(answer, mention_author=False)
        print(f"[✓] Cevap gönderildi: {answer}")

        history.append({"role": "user", "content": question})
        history.append({"role": "assistant", "content": answer})
        
        if len(history) > MAX_HISTORY * 2:
            channel_history[channel_id] = history[-MAX_HISTORY * 2:]

    except discord.Forbidden:
        print("[✗] Mesaj gönderme yetkisi yok.")
    except discord.HTTPException as e:
        print(f"[✗] HTTP Hatası: {e}")
    except Exception as e:
        print(f"[✗] Beklenmeyen Hata: {e}")

client.run(TOKEN)