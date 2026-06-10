# EPUB AI Translator

EPUB AI Translator is a Python desktop and CLI tool for translating `.epub` books with a local Ollama model. It reads an EPUB file, translates human-readable text, and writes a new translated EPUB while preserving the original book structure as much as possible.

> Current version: MVP 0.1  
> Main focus: EPUB input/output, Ollama translation, JSON cache, and a usable GUI.

---

## Tiếng Việt

### 1. Tính năng hiện có

- Chỉ nhận file đầu vào có định dạng `.epub`.
- Xuất ra một file `.epub` mới đã dịch.
- Giữ lại cấu trúc EPUB nhiều nhất có thể:
  - chapters
  - spine
  - table of contents
  - images
  - CSS
  - metadata
  - cover
- Chỉ dịch text trong các thẻ:
  - `p`
  - `h1`, `h2`, `h3`, `h4`
  - `li`
  - `blockquote`
- Bỏ qua images, CSS, scripts, navigation file, links và cấu trúc nội bộ của EPUB.
- Dùng Ollama local qua HTTP API.
- Có cache JSON để tiếp tục dịch lại nếu bị dừng giữa chừng.
- Có giao diện PySide6 với:
  - chọn file EPUB
  - chọn ngôn ngữ đích
  - chọn model Ollama
  - chọn thư mục output
  - nút Start / Cancel
  - thanh tiến trình
  - khung log bên phải

Lưu ý MVP: format inline như `<em>`, `<strong>`, `<span>` trong đoạn văn có thể bị đơn giản hóa. Cấu trúc tổng thể của EPUB vẫn được ưu tiên giữ lại.

### 2. Yêu cầu

- Windows, macOS, hoặc Linux.
- Python 3.11 trở lên.
- Ollama đã cài đặt và đang chạy.
- Một model Ollama đã được pull, ví dụ:
  - `qwen2.5:7b`
  - `qwen3.5:9b`

### 3. Cài đặt từng bước trên Windows PowerShell

Mở PowerShell tại thư mục project:

```powershell
cd D:\translator_tool
```

Tạo virtual environment:

```powershell
python -m venv .venv
```

Kích hoạt virtual environment:

```powershell
.\.venv\Scripts\Activate.ps1
```

Nếu PowerShell báo lỗi execution policy, chạy lệnh này trong terminal hiện tại rồi kích hoạt lại:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

Cài dependencies:

```powershell
pip install -r requirements.txt
```

Kiểm tra Ollama:

```powershell
ollama list
```

Nếu chưa có model, pull model:

```powershell
ollama pull qwen3.5:9b
```

Đảm bảo Ollama đang chạy:

```powershell
ollama serve
```

Nên chạy `ollama serve` ở một terminal riêng và giữ terminal đó mở. Nếu Ollama đã chạy sẵn ở background, lệnh `ollama serve` có thể báo port đang được sử dụng. Trường hợp đó là bình thường.

### 4. Chạy bằng GUI

Trong PowerShell đã kích hoạt `.venv`, chạy:

```powershell
python app.py
```

Các bước trong giao diện:

1. Bấm **Browse** ở dòng **Input EPUB** và chọn file `.epub`.
2. Chọn **Target Language**, ví dụ `Vietnamese`.
3. Chọn hoặc nhập **Ollama Model**, ví dụ `qwen3.5:9b`.
4. Chọn **Output Folder**.
5. Giữ **Use cache** nếu muốn lưu/tái sử dụng kết quả đã dịch.
6. Giữ **Resume from previous translation** nếu muốn tiếp tục từ cache cũ.
7. Bấm **Start**.
8. Theo dõi tiến trình và log ở khung bên phải.

File kết quả sẽ được tạo trong thư mục output, ví dụ:

```text
book_vietnamese.epub
```

### 5. Chạy bằng CLI

Dịch và chỉ định đường dẫn output:

```powershell
python app.py --input book.epub --target Vietnamese --model qwen3.5:9b --output output\book_vi.epub
```

Dịch và chỉ định output folder:

```powershell
python app.py --input book.epub --target Vietnamese --model qwen3.5:9b --output output
```

Tắt cache:

```powershell
python app.py --input book.epub --target Vietnamese --model qwen3.5:9b --output output --no-cache
```

Không load cache cũ, bắt đầu cache mới:

```powershell
python app.py --input book.epub --target Vietnamese --model qwen3.5:9b --output output --no-resume
```

### 6. Cấu hình model mặc định

Mặc định code dùng:

```text
qwen2.5:7b
```

Có thể đổi model mặc định cho PowerShell hiện tại bằng biến môi trường:

```powershell
$env:EPUB_AI_TRANSLATOR_MODEL = "qwen3.5:9b"
python app.py
```

Hoặc lưu vĩnh viễn cho các terminal mới:

```powershell
setx EPUB_AI_TRANSLATOR_MODEL qwen3.5:9b
```

### 7. Cache và resume

Mặc định cache được lưu trong file:

```text
.epub_ai_translator_cache.json
```

File này nằm trong thư mục output. Cache key gồm:

- text gốc
- target language
- model name

Nếu đang dịch mà bị cancel, crash, hoặc tắt app, lần sau có thể chạy lại với **Use cache** và **Resume from previous translation** để dùng lại các đoạn đã dịch.

### 8. Lưu ý với Qwen và thinking mode

Một số model Qwen trên Ollama, ví dụ `qwen3.5:9b`, có thinking mode. Nếu thinking mode bật, response có thể có phần `thinking` và đôi khi `content` bị rỗng.

Tool đã xử lý việc này bằng cách:

- gửi `think: false` khi gọi Ollama `/api/chat`
- loại bỏ khối `<think>...</think>` nếu model trả về trong content
- yêu cầu prompt không trả chain-of-thought/reasoning

Nếu vẫn gặp lỗi empty translation:

1. Kiểm tra model có tồn tại:

   ```powershell
   ollama list
   ```

2. Kiểm tra Ollama URL trong GUI là:

   ```text
   http://localhost:11434
   ```

3. Thử test nhanh:

   ```powershell
   python -c "from core.translator import OllamaBackend; print(OllamaBackend().translate('Hello world.', 'Vietnamese', 'qwen3.5:9b'))"
   ```

4. Cập nhật Ollama nếu bạn đang dùng bản cũ.

### 9. Giới hạn hiện tại của MVP

- Chưa giữ inline formatting một cách hoàn hảo.
- Chưa có glossary.
- Chưa có batch translation nhiều đoạn trong một request.
- Chưa có đóng gói PyInstaller.
- Tốc độ phụ thuộc vào model và máy local.

### 10. Hướng phát triển tiếp theo

1. Giữ inline HTML formatting tốt hơn.
2. Thêm glossary JSON.
3. Dịch theo batch 5-10 đoạn/request.
4. Thêm backend llama.cpp hoặc OpenAI-compatible local API.
5. Đóng gói app bằng PyInstaller.

---

## English

### 1. Features

- Accepts `.epub` input only.
- Writes a new translated `.epub`.
- Preserves EPUB structure and assets as much as possible.
- Translates readable text in `p`, `h1`, `h2`, `h3`, `h4`, `li`, and `blockquote`.
- Skips images, CSS, scripts, nav files, links, and EPUB internals.
- Uses Ollama's local HTTP API.
- Saves a JSON translation cache after every successful segment.
- Provides a PySide6 GUI with progress, cancel support, and a side log panel.

MVP limitation: inline formatting such as `<em>`, `<strong>`, and `<span>` may be simplified.

### 2. Step-by-step setup

From the project folder:

```powershell
cd D:\translator_tool
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Install and run Ollama, then pull a model:

```powershell
ollama pull qwen3.5:9b
ollama serve
```

If Ollama is already running in the background, `ollama serve` may report that the port is already in use. That is okay.

### 3. GUI usage

```powershell
python app.py
```

Then:

1. Choose an EPUB file.
2. Choose the target language.
3. Choose or enter the Ollama model name.
4. Choose an output folder.
5. Keep cache/resume enabled if you want resumable translation.
6. Click **Start**.
7. Watch progress and logs in the right-side log panel.

### 4. CLI usage

```powershell
python app.py --input book.epub --target Vietnamese --model qwen3.5:9b --output output\book_vi.epub
```

You can also pass an output folder:

```powershell
python app.py --input book.epub --target Vietnamese --model qwen3.5:9b --output output
```

Disable cache:

```powershell
python app.py --input book.epub --target Vietnamese --model qwen3.5:9b --output output --no-cache
```

Start without loading an existing cache:

```powershell
python app.py --input book.epub --target Vietnamese --model qwen3.5:9b --output output --no-resume
```

### 5. Cache

By default, translations are cached in:

```text
.epub_ai_translator_cache.json
```

The cache file is saved next to the output EPUB. The cache key uses:

- original text
- target language
- model name

### 6. Qwen thinking mode note

Some Qwen models, including `qwen3.5:9b`, may return a separate `thinking` field. The app disables thinking by sending `think: false` to Ollama and strips `<think>...</think>` blocks if they appear.

### 7. Roadmap

1. Better inline HTML preservation.
2. Glossary JSON support.
3. Batch translation.
4. llama.cpp or OpenAI-compatible local backend.
5. PyInstaller packaging.
