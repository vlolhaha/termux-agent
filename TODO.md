# TODO

## Đang làm
- (không còn mục mở)

## Đã xong
- [x] Khung project Python + web UI kiểu ChatGPT
- [x] System prompt & 45 tool schema của OpenCode v2.3.0
- [x] Code Mode `execute` qua Node.js
- [x] Skill / MCP / Plugin
- [x] Tool `todowrite` (OpenCode), lệnh `/todo`, todo hiển thị trong Activity drawer
- [x] Fallback khi chưa cấu hình MCP (browser/Railway tool trả "unavailable")
- [x] Test cho `store.py`, `skills.py`, `agent.py`, `tools.py`, `mcp.py`, `server.py`:
      `python3 -m unittest discover -s tests -v`

## Sửa lỗi đã xong
- [x] `agent.py`: đọc body HTTP 400/401 hai lần làm mất thông báo lỗi
- [x] `agent.py`: lỗi không phải dừng bị ném ra ngoài stream SSE
- [x] `agent.py`: legacy repair xoá cặp tool-call/result hợp lệ gây lặp vô hạn
- [x] `tools.py`: `edit` chuẩn hoá dấu ngoặc thông minh không chạy (sai khóa `str.maketrans`)
- [x] `tools.py`: `patch` xoá nhầm dòng khi hunk không khớp
- [x] `tools.py`: `glob` với `hidden` không trả file ẩn; `shell` timeout âm; `grep` báo lỗi regex
- [x] `mcp.py`: chờ phản hồi `notifications/initialized` gây timeout khi khởi động; rò pipe
- [x] `skills.py`: precedence sai khi đọc tên/mô tả frontmatter
- [x] `server.py`: chuẩn hoá base URL dùng chung, thêm User-Agent, bảo vệ lỗi giữa SSE stream
