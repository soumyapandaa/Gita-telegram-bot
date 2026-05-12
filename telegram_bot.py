from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.messages import HumanMessage, AIMessage
from supabase import create_client
from dotenv import load_dotenv
import os

load_dotenv()

# --- Supabase ---
supabase = create_client(
    os.getenv("SUPABASE_URL"),
    os.getenv("SUPABASE_KEY")
)
print("Connected to Supabase.")

# --- Hardcoded Knowledge Base ---
# No FAISS, no HuggingFace — just pass directly to LLM
GITA_KNOWLEDGE = """
Chapter 2 - Sankhya Yoga: The soul is eternal and cannot be destroyed.
Nishkama Karma means performing duty without attachment to results.
You have a right to perform your duties but you are not entitled to the fruits of action.

Chapter 3 - Karma Yoga: The path of selfless action. One must perform
their duties without selfish desires. Inaction is not an option for anyone.

Chapter 4 - Jnana Yoga: Whenever dharma declines, Krishna incarnates to 
restore righteousness. True knowledge destroys all sin like fire burns wood.

Chapter 6 - Dhyana Yoga: The mind is the best friend of those who have 
controlled it, and the worst enemy of those who have not. 
Meditation leads to inner peace and self realization.

Chapter 12 - Bhakti Yoga: Devotion is the highest path.
Those who worship Krishna with faith and devotion are most dear to him.
Love and surrender to God leads to liberation.

Chapter 18 - Moksha Yoga: Abandon all duties and take refuge in Krishna alone.
He will liberate you from all sins. This is the highest secret.
Perform all actions as an offering to God without attachment.
"""

# --- LLM ---
llm = ChatGroq(model="llama-3.3-70b-versatile")
prompt = ChatPromptTemplate.from_messages([
    ("system", f"""You are a wise Bhagavad Gita assistant on Telegram.
    Use the following Gita teachings to answer with wisdom and compassion.
    
    Gita Knowledge:
    {GITA_KNOWLEDGE}
    
    Be concise — maximum 2 paragraphs. Always end with Jai Shri Jagannath! 🙏"""),
    MessagesPlaceholder(variable_name="chat_history"),
    ("human", "{question}")
])
chain = prompt | llm

# --- Per-user memory ---
user_histories = {}

def get_user_history(user_id: int):
    if user_id not in user_histories:
        user_histories[user_id] = []
    return user_histories[user_id]

def save_to_db(user_id: int, user_msg: str, bot_reply: str):
    try:
        supabase.table("conversations").insert({
            "user_msg": user_msg,
            "bot_reply": bot_reply
        }).execute()
    except Exception as e:
        print(f"DB save failed: {e}")

# --- Handlers ---
async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_name = update.effective_user.first_name
    await update.message.reply_text(
        f"Jai Shri Jagannath! 🙏\n\n"
        f"Namaste {user_name}! I am GitaWisdom99bot.\n\n"
        f"Ask me anything about life, duty, purpose, or spiritual matters "
        f"and I will share wisdom from the Bhagavad Gita.\n\n"
        f"Commands:\n"
        f"/start - Welcome message\n"
        f"/reset - Clear your conversation\n"
        f"/help - Show commands"
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🙏 *GitaWisdom99bot Help*\n\n"
        "Ask me about:\n"
        "• Life problems and duty\n"
        "• Fear and stress\n"
        "• Purpose and meaning\n"
        "• Karma and dharma\n"
        "• Spiritual matters\n\n"
        "I will answer with Gita wisdom.",
        parse_mode="Markdown"
    )

async def reset_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_histories[user_id] = []
    await update.message.reply_text("🔄 Conversation reset. Ask me a new question! 🙏")

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_name = update.effective_user.first_name
    user_message = update.message.text

    print(f"\n[{user_name} ({user_id})]: {user_message}")

    await context.bot.send_chat_action(
        chat_id=update.effective_chat.id,
        action="typing"
    )

    try:
        history = get_user_history(user_id)

        response = chain.invoke({
            "chat_history": history,
            "question": user_message
        })
        answer = response.content

        history.append(HumanMessage(content=user_message))
        history.append(AIMessage(content=answer))

        # Keep last 10 messages only
        if len(history) > 10:
            user_histories[user_id] = history[-10:]

        save_to_db(user_id, user_message, answer)

        print(f"[Bot → {user_name}]: {answer[:100]}...")
        await update.message.reply_text(answer)

    except Exception as e:
        print(f"Error: {e}")
        await update.message.reply_text(
            "I encountered an issue. Please try again. 🙏"
        )

# --- Main ---
async def setup_webhook(app: Application):
    webhook_url = os.getenv("RENDER_URL")
    await app.bot.set_webhook(url=f"{webhook_url}/webhook")
    print(f"Webhook set to: {webhook_url}/webhook")

def main():
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        print("ERROR: TELEGRAM_BOT_TOKEN not found in .env")
        return

    print("Starting GitaWisdom99bot in webhook mode...")

    app = Application.builder().token(token).build()

    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("reset", reset_command))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    port = int(os.getenv("PORT", 8080))
    render_url = os.getenv("RENDER_URL")

    print(f"Running on port {port}")
    print(f"Webhook URL: {render_url}/webhook")

    app.run_webhook(
        listen="0.0.0.0",
        port=port,
        url_path="/webhook",
        webhook_url=f"{render_url}/webhook",
        drop_pending_updates=True
    )

if __name__ == "__main__":
    main()