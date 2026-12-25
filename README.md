# Termux Agent

AI agent Python + giao diện web kiểu ChatGPT, chạy được trên **Termux (Android)**.
Không dùng litellm, không dùng database, **chỉ Python standard library**. Node.js được
dùng (tuỳ chọn) cho Code Mode `execute`.

```sh
pkg install python nodejs
cd W-agent
sh start.sh
# mở http://127.0.0.1:8080 trên trình duyệt điện thoại
```

Trên máy thường / Railway: `python3 server.py --port 8080` → `http://0.0.0.0:8080`.

## Cấu hình

Mở **Settings** trên giao diện (hoặc sửa `config.json`):

| Trường | Ý nghĩa |
| --- | --- |
| Base URL | Endpoint OpenAI-compatible, ví dụ `https://api.openai.com/v1` hoặc gateway của bạn |
| API Key | Gửi dưới dạng `Authorization: Bearer ...` |
| Model | Tên model, bấm **Load models** để lấy từ `/v1/models` |
| Workspace | Thư mục gốc cho tool `shell`, `read`, `write`, `edit`, `glob`, `grep` |
| Extra system prompt | Thêm instruction của bạn sau system prompt mặc định |

Agent không giới hạn số vòng tool-call: nó chạy tới khi có câu trả lời cuối
hoặc tới khi bạn bấm **Stop** / nhấn `Esc`.

`Test connection` gửi một request nhỏ không stream để kiểm tra base URL/key/model.

## Connect provider (OAuth / API key)

Gõ `/connect` (hoặc nút **Connect** trong menu) để mở menu kết nối:

| Provider | Cách đăng nhập | Ghi chú |
| --- | --- | --- |
| OpenAI · ChatGPT | device code | Đăng nhập tài khoản ChatGPT, dùng model Codex theo gói (kể cả Free). Không cần API key. |
| OpenAI API key | API key | Gọi `https://api.openai.com/v1`. |
| GitHub Copilot | device code | Tài khoản GitHub có Copilot (Free/Pro/Business). |
| Google Gemini | API key | Endpoint OpenAI-compatible `https://generativelanguage.googleapis.com/v1beta/openai`. |
| GitHub token | Personal Access Token | Dùng cho `git`/`gh` (push, pull, tạo repo). Không đổi model đang dùng. |

- Device code: web hiện mã và link, bạn mở link, nhập mã, xong tự kết nối.
- Token OAuth được tự làm mới và lưu trong `config.json` (đã gitignore).
- Khi đã gắn GitHub token, tool `shell`/`bash` có `GITHUB_TOKEN` và `GH_TOKEN`,
  `git push`/`git pull` qua HTTPS tự xác thực. Token không bị trả ra API công khai.
- Với OpenAI ChatGPT (Codex), agent gọi Responses API `chatgpt.com/backend-api/codex`
  và stream câu trả lời + tool call ngay khi nhận về.

## System prompt & tools

- `assets/system_prompt.txt`: system prompt mặc định cho coding agent (placeholder
  `{{MODEL_NAME}}`, `{{MODEL_ID}}`, `{{DATE}}`, `{{CWD}}`, `{{IS_GIT}}` được thay lúc chạy).
- `assets/opencode_tools.json`: **45 tool schema** được gộp từ các bản capture thật của
  `opencode2api` (41 tool OpenCode v2.3.0 + `patch` từ capture v2 + `bash`, `task`,
  `todowrite` từ capture v1): `shell`/`bash`, `read`, `write`, `edit`, `patch`,
  `glob`, `grep`, `webfetch`, `websearch`, `skill`, `subagent`/`task`, `todowrite`,
  `question`, `execute`, 24 tool `playwright_browser_*`, 4 tool `railway-machine_*`.
- Một `<system-reminder>` được nối thêm để liệt kê tool đang có và cấu hình plugin/skill.

Các tool browser/Railway sẽ được forward sang MCP server nếu bạn cấu hình; nếu không
chúng trả về thông báo "unavailable" thay vì làm sai.

## Code Mode với Node.js

Tool `execute` chạy JavaScript thật qua `assets/code_mode.js`. Trong JS bạn có thể gọi:

```js
const files = await tools.glob({ pattern: "**/*.py", path: "." });
const first = await tools.opencode.read({ path: files[0], limit: 40 });
console.log(first);
return { count: files.length };
```

`tools.shell(...)` và `tools.opencode.shell(...)` đều được hỗ trợ. Kết quả `console.*`
và giá trị `return` được trả lại cho model. Nếu không có Node (`pkg install nodejs`),
tool vẫn tồn tại nhưng báo lỗi rõ ràng.

## Skill / MCP / Plugin

- **Skill**: tạo `skills/<tên>/SKILL.md` với frontmatter `name`, `description`.
  Model gọi tool `skill` để đọc; gõ `/<tên>` trong composer để chèn nhanh.
  Ví dụ: `skills/web-research/SKILL.md`.
- **MCP**: sửa `mcp.json`:

```json
{
  "mcpServers": {
    "filesystem": {
      "command": "npx",
      "args": ["-y", "@modelcontextprotocol/server-filesystem", "/sdcard"]
    },
    "remote": { "url": "https://example.com/mcp", "headers": {} }
  }
}
```

Hỗ trợ stdio và streamable HTTP. Tool MCP được expose dưới tên `mcp__<server>__<tool>`.
Nếu server có tool trùng tên `playwright_browser_*` hoặc `railway-machine_*`, tool đó
được dùng cho các native tool tương ứng của OpenCode.

- **Plugin**: tạo `plugins/<tên>.py` export `TOOLS`, `HANDLERS`, hoặc hàm
  `register(ctx)`. Xem `plugins/example.py.disabled` → đổi tên thành `.py` để bật.

## Session & file

- Mỗi session là một file JSON trong `./session/<id>.json`: messages, reasoning,
  tool calls/results, activity, token totals. Đổi tên/xoá file là xoá session.
- Nút **+** → **Upload files** hoặc **Upload image**. File lưu trong `./upload/<session>/`.
- File text (< 200 KB) được nhúng vào message (tối đa 20k ký tự); file khác chỉ gửi
  đường dẫn cho tool `read`.
- Ảnh (≤ 8 MB) được gửi cho model dạng `image_url` (`data:` base64), tự resize ở
  client nếu lớn, có thumbnail + xem full-size. Cần model hỗ trợ vision.
- Gõ `/` trong ô nhập để mở menu lệnh: `/new`, `/clear`, `/connect`, `/settings`, `/model`,
  `/tools`, `/usage`, `/todo`, `/help` + toàn bộ skill.
- Tin nhắn của bạn hiện ngay khi gửi; câu trả lời của agent stream dần theo từng token.

## Giao diện

- Sidebar danh sách chat, tìm kiếm, xoá; theme sáng/tối.
- Header: chọn model, badge token (`prompt / completion · total`), activity drawer.
- Trong lúc chạy: thought stream, thẻ tool (đang chạy / xong / lỗi + thời gian + output),
  token delta, trạng thái từng vòng lặp.
- Icon toàn bộ là SVG inline, không dùng emoji.

## API

`GET /api/config`, `POST /api/config`, `GET /api/models`, `POST /api/test`,
`GET /api/sessions`, `POST /api/session/new`, `GET|DELETE /api/session/<id>`,
`POST /api/chat` (SSE), `POST /api/upload`, `GET /api/tools`, `/api/skills`,
`/api/plugins`, `/api/mcp`, `/api/commands`, `POST /api/reload`,
`GET /api/connect/providers`, `GET /api/connect/status`, `POST /api/connect/device`,
`POST /api/connect/apikey`, `POST /api/connect/disconnect`.

## Tests

Bộ test dùng Python standard library (`unittest`), không cần mạng hay API key
(một mock OpenAI server chạy tại chỗ).

```sh
python3 -m unittest discover -s tests -v
```

Bao phủ: `store.py`, `skills.py`, `agent.py` (ThinkRouter, vòng lặp tool,
HTTP 400 legacy repair, lỗi HTTP, huỷ giữa chừng, subagent, stream token trực tiếp,
vòng lặp Responses API của Codex), `providers.py` (device code, refresh token,
API key, GitHub token), toàn bộ tool trong `tools.py` (gồm Code Mode qua Node.js),
MCP stdio (gồm `notifications/initialized`), và API HTTP của `server.py`
(SSE chat, upload, stop, session, models, test, connect).

## Lưu ý Termux

- Cấp quyền lưu trữ: `termux-setup-storage` nếu muốn workspace ở `/sdcard`.
- Một số API từ chối request nếu thiếu `User-Agent`; agent đã gửi UA mặc định.
- Vite/reload không cần thiết: web app là HTML/CSS/JS tĩnh, sửa file là reload trang.
