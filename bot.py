import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, ContextTypes, filters
import yt_dlp
import re

# Configuración de logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Token del bot (reemplazar con tu token)
BOT_TOKEN = '8494958644:AAHzoGL2kEWBHkIsgHvrZ3USLHA4XprrCp4'

# Función para validar URL de YouTube
def is_youtube_url(url):
    youtube_regex = (
        r'(https?://)?(www\.)?'
        '(youtube|youtu|youtube-nocookie)\.(com|be)/'
        '(watch\?v=|embed/|v/|.+\?v=)?([^&=%\?]{11})')
    return re.match(youtube_regex, url) is not None

# Comando /start
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        '¡Hola! 👋\n\n'
        'Soy un bot de análisis de videos de YouTube.\n\n'
        '📹 Envíame un enlace de YouTube y te mostraré todos los formatos disponibles.\n\n'
        'Comandos disponibles:\n'
        '/start - Mostrar este mensaje\n'
        '/help - Ayuda'
    )

# Comando /help
async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        '📖 *Ayuda del Bot*\n\n'
        '1️⃣ Envía un enlace de YouTube\n'
        '2️⃣ Espera a que analice el video\n'
        '3️⃣ Selecciona el formato que deseas\n'
        '4️⃣ Descarga tu video\n\n'
        '*Formatos soportados:*\n'
        '• Videos: 144p, 240p, 360p, 480p, 720p, 1080p, 1440p, 4K\n'
        '• Audio: MP3, M4A\n\n'
        'Nota: Las descargas pueden tardar dependiendo del tamaño del video.',
        parse_mode='Markdown'
    )

# Función para obtener información del video
async def get_video_info(url):
    ydl_opts = {
        'quiet': True,
        'no_warnings': True,
        'extract_flat': False,
    }
    
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            return info
    except Exception as e:
        logger.error(f"Error al obtener info: {e}")
        return None

# Función para formatear los formatos disponibles
def format_available_formats(formats):
    video_formats = {}
    audio_formats = []
    
    for f in formats:
        if f.get('vcodec') != 'none' and f.get('acodec') != 'none':
            # Video con audio
            height = f.get('height')
            if height:
                quality = f"{height}p"
                ext = f.get('ext', 'mp4')
                filesize = f.get('filesize') or f.get('filesize_approx', 0)
                size_mb = filesize / (1024 * 1024) if filesize else 0
                
                key = f"{quality}_{ext}"
                if key not in video_formats or size_mb > video_formats[key]['size']:
                    video_formats[key] = {
                        'format_id': f['format_id'],
                        'quality': quality,
                        'ext': ext,
                        'size': size_mb,
                        'note': f.get('format_note', '')
                    }
        
        elif f.get('acodec') != 'none' and f.get('vcodec') == 'none':
            # Solo audio
            abr = f.get('abr', 0)
            ext = f.get('ext', 'unknown')
            filesize = f.get('filesize') or f.get('filesize_approx', 0)
            size_mb = filesize / (1024 * 1024) if filesize else 0
            
            audio_formats.append({
                'format_id': f['format_id'],
                'quality': f"{int(abr)}kbps" if abr else "Audio",
                'ext': ext,
                'size': size_mb
            })
    
    return video_formats, audio_formats

# Manejador de mensajes con enlaces
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.message.text
    
    if not is_youtube_url(message):
        await update.message.reply_text(
            '❌ Por favor, envía un enlace válido de YouTube.\n\n'
            'Ejemplo: https://www.youtube.com/watch?v=...'
        )
        return
    
    # Mensaje de espera
    wait_msg = await update.message.reply_text('🔍 Analizando video...')
    
    # Obtener información del video
    info = await get_video_info(message)
    
    if not info:
        await wait_msg.edit_text('❌ Error al analizar el video. Verifica el enlace e intenta de nuevo.')
        return
    
    # Información del video
    title = info.get('title', 'Sin título')
    duration = info.get('duration', 0)
    uploader = info.get('uploader', 'Desconocido')
    thumbnail = info.get('thumbnail', '')
    
    duration_str = f"{duration // 60}:{duration % 60:02d}" if duration else "N/A"
    
    # Obtener formatos
    formats = info.get('formats', [])
    video_formats, audio_formats = format_available_formats(formats)
    
    # Crear botones
    keyboard = []
    
    # Ordenar formatos de video por calidad
    sorted_videos = sorted(
        video_formats.items(),
        key=lambda x: int(x[1]['quality'].replace('p', ''))
    )
    
    for key, fmt in sorted_videos:
        size_str = f" ({fmt['size']:.1f} MB)" if fmt['size'] > 0 else ""
        button_text = f"🎥 {fmt['quality']} {fmt['ext'].upper()}{size_str}"
        keyboard.append([InlineKeyboardButton(
            button_text,
            callback_data=f"dl_{fmt['format_id']}_{message}"
        )])
    
    # Agregar opción de solo audio
    if audio_formats:
        best_audio = max(audio_formats, key=lambda x: x['size'])
        size_str = f" ({best_audio['size']:.1f} MB)" if best_audio['size'] > 0 else ""
        keyboard.append([InlineKeyboardButton(
            f"🎵 Audio {best_audio['ext'].upper()}{size_str}",
            callback_data=f"dl_{best_audio['format_id']}_{message}"
        )])
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    # Enviar información con opciones
    caption = (
        f"📹 *{title}*\n\n"
        f"👤 Canal: {uploader}\n"
        f"⏱ Duración: {duration_str}\n\n"
        f"Selecciona el formato que deseas descargar:"
    )
    
    await wait_msg.delete()
    
    if thumbnail:
        await update.message.reply_photo(
            photo=thumbnail,
            caption=caption,
            reply_markup=reply_markup,
            parse_mode='Markdown'
        )
    else:
        await update.message.reply_text(
            caption,
            reply_markup=reply_markup,
            parse_mode='Markdown'
        )

# Manejador de callbacks para descargas
async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    # Parsear datos
    data = query.data.split('_', 2)
    format_id = data[1]
    url = data[2]
    
    await query.edit_message_caption(
        caption="⬇️ Descargando... Por favor espera.\n\n"
                "Esto puede tomar varios minutos dependiendo del tamaño del video.",
        parse_mode='Markdown'
    )
    
    # Opciones de descarga
    ydl_opts = {
        'format': format_id,
        'outtmpl': '%(title)s.%(ext)s',
        'quiet': True,
    }
    
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            filename = ydl.prepare_filename(info)
            
            # Enviar archivo
            await query.message.reply_document(
                document=open(filename, 'rb'),
                caption=f"✅ *Descarga completada*\n\n{info.get('title', 'Video')}",
                parse_mode='Markdown'
            )
            
            # Limpiar archivo
            import os
            os.remove(filename)
            
    except Exception as e:
        logger.error(f"Error en descarga: {e}")
        await query.message.reply_text(
            '❌ Error al descargar el video. Intenta con otro formato.'
        )

# Función principal
def main():
    # Crear aplicación
    application = Application.builder().token(BOT_TOKEN).build()
    
    # Registrar manejadores
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    application.add_handler(CallbackQueryHandler(button_callback))
    
    # Iniciar bot
    logger.info("Bot iniciado...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == '__main__':
    main()