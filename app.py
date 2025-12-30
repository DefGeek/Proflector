import os
import openai
from flask import Flask, render_template, request, jsonify, send_file, session
from werkzeug.utils import secure_filename
from dotenv import load_dotenv
import docx
import PyPDF2
from striprtf.striprtf import rtf_to_text
import re
import math
import subprocess
import json
from datetime import datetime
import tempfile
import hashlib

load_dotenv()

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-here'
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['RESULTS_FOLDER'] = 'results'
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024

ALLOWED_EXTENSIONS = {'.txt', '.doc', '.docx', '.pdf', '.rtf'}

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(app.config['RESULTS_FOLDER'], exist_ok=True)

client = openai.OpenAI(
    api_key=os.getenv('OPENAI_API_KEY'),
    base_url=os.getenv('OPENAI_BASE_URL', 'https://api.openai.com/v1')
)

# Словарь для хранения результатов в памяти (временное решение)
analysis_results = {}


def save_analysis_result(result_id, result_data, original_info):
    """Сохраняет результат анализа в файл"""
    try:
        filename = f"analysis_{result_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        filepath = os.path.join(app.config['RESULTS_FOLDER'], filename)

        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(f"=== АНАЛИЗ ТЕКСТА ===\n\n")
            f.write(f"Дата анализа: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
            f.write(f"Оригинальный текст: {original_info.get('type', 'unknown')}\n")
            if original_info.get('type') == 'file':
                f.write(f"Файл оригинала: {original_info.get('filename', 'unknown')}\n\n")

            f.write(f"Анализируемый текст: {result_data['name']}\n")
            f.write(f"Тип: {result_data['type']}\n")
            f.write(f"Процент соответствия: {result_data['percentage']}\n\n")

            f.write(f"=== ПОЛНЫЙ ОТВЕТ AI ===\n\n")
            f.write(result_data.get('analysis', 'Нет данных анализа'))

        # Сохраняем в памяти для быстрого доступа
        analysis_result_id = f"{result_id}_{hashlib.md5(filename.encode()).hexdigest()[:8]}"
        analysis_results[analysis_result_id] = {
            'filepath': filepath,
            'filename': filename,
            'result_data': result_data,
            'timestamp': datetime.now().isoformat()
        }

        return analysis_result_id, filename

    except Exception as e:
        print(f"Ошибка сохранения результата: {str(e)}")
        return None, None


import re
import math

def calculate_semantic_similarity(original: str, transcribed: str) -> str:
    def get_words(text):
        # Извлекаем слова на русском, английском и с цифрами
        # Используем Unicode для поддержки всех языков
        words = re.findall(r'\b[а-яёa-z][а-яёa-z0-9]*\b', text.lower(), re.IGNORECASE)
        return words

    words1 = get_words(original)
    words2 = get_words(transcribed)

    if not words1 or not words2:
        return "0%"

    all_words = list(set(words1 + words2))

    def compute_tf(words):
        word_count = len(words)
        if word_count == 0:
            return {}
        tf_dict = {}
        for word in words:
            tf_dict[word] = tf_dict.get(word, 0) + 1
        for word in tf_dict:
            tf_dict[word] = tf_dict[word] / word_count
        return tf_dict

    tf1 = compute_tf(words1)
    tf2 = compute_tf(words2)

    # Если один из TF пуст (маловероятно, но для надежности)
    if not tf1 or not tf2:
        return "0%"

    num_docs = 2
    idf_dict = {}

    for word in all_words:
        count = 0
        if word in tf1:
            count += 1
        if word in tf2:
            count += 1
        # Используем smoothing
        idf_dict[word] = math.log((num_docs + 1) / (count + 1)) + 1

    vector1 = []
    vector2 = []

    for word in all_words:
        tf_idf1 = tf1.get(word, 0) * idf_dict.get(word, 0)
        tf_idf2 = tf2.get(word, 0) * idf_dict.get(word, 0)
        vector1.append(tf_idf1)
        vector2.append(tf_idf2)

    dot_product = sum(a * b for a, b in zip(vector1, vector2))
    magnitude1 = math.sqrt(sum(a * a for a in vector1))
    magnitude2 = math.sqrt(sum(b * b for b in vector2))

    if magnitude1 * magnitude2 == 0:
        return "0%"

    cosine_similarity = dot_product / (magnitude1 * magnitude2)
    percentage = cosine_similarity * 100
    percentage = max(0, min(100, percentage))

    return f"{round(percentage)}%"


def parse_comparison_result(result):
    parsed = {
        'logic': '',
        'missing': [],
        'added': [],
        'errors': [],
        'full_result': result
    }

    lines = result.split('\n')
    current_section = None

    for line in lines:
        line = line.strip()

        if line.startswith('ЛОГИКА:'):
            current_section = 'logic'
            logic_content = line.replace('ЛОГИКА:', '', 1).strip()
            if logic_content:
                parsed['logic'] = logic_content
            continue
        elif line.startswith('ПРОПУЩЕНО:'):
            current_section = 'missing'
            continue
        elif line.startswith('ДОБАВЛЕНО:'):
            current_section = 'added'
            continue
        elif line.startswith('ОШИБКИ:'):
            current_section = 'errors'
            continue

        if current_section == 'logic' and line and not line.startswith(('ПРОПУЩЕНО', 'ДОБАВЛЕНО', 'ОШИБКИ')):
            if parsed['logic']:
                parsed['logic'] += ' ' + line
            else:
                parsed['logic'] = line
        elif current_section in ['missing', 'added', 'errors'] and line and line[0].isdigit():
            item = line[2:].strip() if len(line) > 2 and line[1] == '.' else line[3:].strip() if len(line) > 3 and line[
                2] == '.' else line
            if item and item not in parsed[current_section]:
                parsed[current_section].append(item)

    return parsed


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in [ext[1:] for ext in ALLOWED_EXTENSIONS]


def read_file_content(file):
    if file and file.filename:
        print("Оригинальное имя:", file.filename)

        # Используем оригинальное имя для определения расширения
        original_filename = file.filename
        ext = os.path.splitext(original_filename)[1].lower()
        print("Расширение из оригинального:", ext)

        # Создаем безопасное имя для сохранения
        filename = secure_filename(file.filename)
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)

        print("Безопасное имя:", filename)
        print("Путь:", filepath)

        try:
            if ext == '.txt':
                for encoding in ['utf-8', 'cp1251', 'windows-1251', 'iso-8859-1', 'koi8-r']:
                    try:
                        with open(filepath, 'r', encoding=encoding) as f:
                            return f.read(), filename, filepath
                    except UnicodeDecodeError:
                        continue
                with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                    return f.read(), filename, filepath

            elif ext == '.docx':
                doc = docx.Document(filepath)
                full_text = []
                for paragraph in doc.paragraphs:
                    full_text.append(paragraph.text)
                content = '\n'.join(full_text)
                print("Содержимое .docx:", content[:100], "...")
                return content, filename, filepath

            elif ext == '.doc':
                result = subprocess.run(['antiword', filepath],
                                        capture_output=True, text=True, encoding='utf-8', errors='ignore')
                if result.returncode == 0:
                    return result.stdout, filename, filepath
                return "Не удалось прочитать .doc файл", filename, filepath

            elif ext == '.pdf':
                text = ""
                with open(filepath, 'rb') as f:
                    pdf_reader = PyPDF2.PdfReader(f)
                    for page in pdf_reader.pages:
                        page_text = page.extract_text()
                        if page_text:
                            text += page_text + "\n"
                return text, filename, filepath

            elif ext == '.rtf':
                with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                    rtf_text = f.read()
                    content = rtf_to_text(rtf_text)
                    return content, filename, filepath

            else:
                with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                    content = f.read()
                    return content, filename, filepath

        except Exception as e:
            content = f"Ошибка при чтении файла: {str(e)}"
            return content, filename, filepath

    return "", "", ""


def compare_texts(original, transcribed):
    prompt = f"""
СРАВНИТЕЛЬНЫЙ АНАЛИЗ ТЕКСТОВ:

ОРИГИНАЛЬНЫЙ ТЕКСТ:
{original}

ТРАНСКРИБИРОВАННЫЙ ТЕКСТ:
{transcribed}

ВЫПОЛНИ СТРОГО ПО СЛЕДУЮЩИМ ПУНКТАМ:

1. СРАВНЕНИЕ ЛОГИКИ:
   - Сравни структуру и последовательность изложения
   - Определи, сохранена ли основная логика

2. ЧЕГО НЕ ХВАТАЕТ в транскрибированном тексте из оригинального:
   - Выдели конкретные фрагменты, которые отсутствуют
   - Перечисли их по пунктам

3. ЧТО НОВОГО в транскрибированном тексте помимо оригинального:
   - Выдели добавленные элементы
   - Перечисли их по пунктам

4. ОШИБКИ в транскрибированном тексте по отношению к оригиналу:
   - Выдели конкретные ошибки и искажения
   - Перечисли их по пунктам

ФОРМАТ ОТВЕТА СТРОГО ТАКОЙ:

ЛОГИКА:
[анализ логики]

ПРОПУЩЕНО:
1. [конкретный пропущенный фрагмент]
2. [следующий пропущенный фрагмент]

ДОБАВЛЕНО:
1. [конкретное добавление]
2. [следующее добавление]

ОШИБКИ:
1. [конкретная ошибка]
2. [следующая ошибка]
"""

    try:
        completion = client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {
                    "role": "system",
                    "content": "Ты проводишь строгий сравнительный анализ текстов. Отвечай точно по заданным пунктам.",
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.1,
        )
        return completion.choices[0].message.content
    except Exception as e:
        return f"Ошибка при анализе текстов: {str(e)}"


@app.route('/', methods=['GET', 'POST'])
def index():
    if request.method == 'POST':
        original_file = request.files.get('original_file')
        original_text = request.form.get('original_text', '').strip()

        if original_file and original_file.filename:
            if not allowed_file(original_file.filename):
                return render_template('index.html',
                                       error="Неподдерживаемый формат файла. Разрешены: TXT, DOC, DOCX, PDF, RTF")

        has_file = original_file and original_file.filename
        has_text = bool(original_text)

        if has_file and has_text:
            return render_template('index.html',
                                   error="Выберите только один вариант для оригинала: либо файл, либо текст")

        if not has_file and not has_text:
            return render_template('index.html',
                                   error="Добавьте оригинальный текст (файл или ввод)")

        if has_file:
            original_content, original_filename, original_filepath = read_file_content(original_file)
            if original_content.startswith("Не удалось") or original_content.startswith("Ошибка"):
                return render_template('index.html',
                                       error=f"Ошибка чтения файла: {original_content}")
            original_file_info = {
                'type': 'file',
                'filename': original_filename,
                'filepath': original_filepath,
                'content': original_content
            }
        else:
            original_content = original_text
            original_file_info = {
                'type': 'text',
                'content': original_content
            }

        transcribed_texts = []
        transcribed_files = request.files.getlist('transcribed_files[]')

        for file in transcribed_files:
            if file and file.filename:
                if not allowed_file(file.filename):
                    transcribed_texts.append({
                        'type': 'file',
                        'name': file.filename,
                        'content': f"ОШИБКА: Неподдерживаемый формат файла"
                    })
                    continue

                text, filename, filepath = read_file_content(file)
                if text and not text.startswith("Не удалось") and not text.startswith("Ошибка"):
                    transcribed_texts.append({
                        'type': 'file',
                        'name': filename,
                        'content': text,
                        'filepath': filepath
                    })
                else:
                    transcribed_texts.append({
                        'type': 'file',
                        'name': file.filename,
                        'content': f"ОШИБКА ЧТЕНИЯ: {text}"
                    })

        for i in range(1, 6):
            text = request.form.get(f'transcribed_text_{i}', '').strip()
            if text:
                transcribed_texts.append({
                    'type': 'text',
                    'name': f'Текст {i}',
                    'content': text
                })

        if not transcribed_texts:
            return render_template('index.html', error="Добавьте хотя бы один транскрибированный текст")

        results = []
        analysis_ids = {}  # Храним ID сохраненных результатов

        for idx, item in enumerate(transcribed_texts, 1):
            if item['content'].startswith('ОШИБКА'):
                results.append({
                    'id': idx,
                    'type': item['type'],
                    'name': item['name'],
                    'percentage': '0%',
                    'parsed': {
                        'logic': item['content'],
                        'missing': [],
                        'added': [],
                        'errors': []
                    },
                    'full_result': item['content'],
                    'content_preview': item['content'][:200] + '...' if len(item['content']) > 200 else item['content'],
                    'original_preview': original_content[:300] + '...' if len(
                        original_content) > 300 else original_content,
                    'filepath': item.get('filepath', '')
                })
                continue

            percentage = calculate_semantic_similarity(original_content, item['content'])
            result = compare_texts(original_content, item['content'])
            parsed_result = parse_comparison_result(result)

            # Сохраняем результат анализа
            # Сохраняем результат анализа
            result_data_for_save = {
                'id': idx,
                'type': item['type'],
                'name': item['name'],
                'percentage': percentage,
                'analysis': result,
                'content_preview': item['content'][:200] + '...' if len(item['content']) > 200 else item['content']
            }

            analysis_id, filename = save_analysis_result(idx, result_data_for_save, original_file_info)

            if analysis_id:
                analysis_ids[idx] = analysis_id

            results.append({
                'id': idx,
                'type': item['type'],
                'name': item['name'],
                'percentage': percentage,
                'parsed': parsed_result,
                'full_result': result,
                'content_preview': item['content'][:200] + '...' if len(item['content']) > 200 else item['content'],
                'original_preview': original_content[:300] + '...' if len(original_content) > 300 else original_content,
                'filepath': item.get('filepath', ''),
                'analysis_id': analysis_id if analysis_id else None  # Добавляем ID для скачивания
            })

        # Сохраняем результаты в сессии
        session['analysis_ids'] = analysis_ids
        session['original_info'] = json.dumps(original_file_info)

        return render_template('results.html',
                               original_info=original_file_info,
                               original_preview=original_content[:300] + '...' if len(
                                   original_content) > 300 else original_content,
                               results=results)

    return render_template('index.html')


@app.route('/download/<filename>', methods=['GET'])
def download_original_file(filename):
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], secure_filename(filename))

    if not os.path.exists(filepath):
        return "Файл не найден", 404

    mimetypes = {
        '.txt': 'text/plain',
        '.doc': 'application/msword',
        '.docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
        '.pdf': 'application/pdf',
        '.rtf': 'application/rtf'
    }

    ext = os.path.splitext(filename)[1].lower()
    mimetype = mimetypes.get(ext, 'application/octet-stream')

    return send_file(filepath,
                     mimetype=mimetype,
                     as_attachment=True,
                     download_name=filename)


@app.route('/download_transcribed/<int:result_id>/<filename>', methods=['GET'])
def download_transcribed_file(result_id, filename):
    # Ищем файл по result_id (индексу результата) и имени файла
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], secure_filename(filename))

    if not os.path.exists(filepath):
        return "Файл не найден", 404

    mimetypes = {
        '.txt': 'text/plain',
        '.doc': 'application/msword',
        '.docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
        '.pdf': 'application/pdf',
        '.rtf': 'application/rtf'
    }

    ext = os.path.splitext(filename)[1].lower()
    mimetype = mimetypes.get(ext, 'application/octet-stream')

    return send_file(filepath,
                     mimetype=mimetype,
                     as_attachment=True,
                     download_name=filename)


@app.route('/download_result/<analysis_id>', methods=['GET'])
def download_result_file(analysis_id):
    try:
        # Получаем сохраненный результат из памяти
        if analysis_id not in analysis_results:
            # Пробуем получить из сессии
            analysis_ids = session.get('analysis_ids', {})
            # Ищем по result_id
            for result_id, saved_id in analysis_ids.items():
                if saved_id == analysis_id:
                    # Проверяем в памяти
                    if saved_id in analysis_results:
                        analysis_id = saved_id
                        break

            if analysis_id not in analysis_results:
                return "Результат не найден или устарел", 404

        result_info = analysis_results.get(analysis_id)

        if not result_info or not os.path.exists(result_info['filepath']):
            return "Файл результата не найден", 404

        # Отправляем файл
        return send_file(
            result_info['filepath'],
            mimetype='text/plain',
            as_attachment=True,
            download_name=f"analysis_{result_info['result_data'].get('id', 'unknown')}_{datetime.now().strftime('%Y%m%d')}.txt"
        )

    except Exception as e:
        return f"Ошибка при скачивании результата: {str(e)}", 500


@app.route('/health', methods=['GET'])
def health_check():
    return jsonify({
        "status": "healthy",
        "openai_configured": bool(os.getenv('OPENAI_API_KEY'))
    })


@app.route('/api/similarity', methods=['POST'])
def api_similarity():
    data = request.json
    if not data or 'original' not in data or 'transcribed' not in data:
        return jsonify({'error': 'Необходимы поля original и transcribed'}), 400

    percentage = calculate_semantic_similarity(data['original'], data['transcribed'])
    return jsonify({
        'percentage': percentage,
        'explanation': 'TF-IDF косинусное сходство - лучший метод для смыслового сравнения'
    })


if __name__ == '__main__':
    app.run(debug=True, port=5000)