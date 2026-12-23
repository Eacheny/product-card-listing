# -*- coding: utf-8 -*-
"""
ChatGPT 连接桥接器 —— 链接已登录的 ChatGPT 页面（谷歌浏览器）。
职责：探测/开启 Chrome 调试端口，并给出 agent-browser 的连接与交互命令。
说明：agent-browser 自带独立 Chromium，不继承现有登录态；要复用"已打开的 ChatGPT"，
      必须让 Chrome 以 --remote-debugging-port=9222 启动，再用 `agent-browser connect 9222` 接管。

用法：
  python scripts/gpt_bridge.py check          # 检查 Chrome 与 9222 调试端口状态
  python scripts/gpt_bridge.py launch-cmd     # 输出带调试端口重启 Chrome 的命令（保留登录态）
  python scripts/gpt_bridge.py cmd <action>   # 输出对应交互的 agent-browser 命令模板
"""
import sys, json, subprocess, urllib.request

PORT = 9222


def check():
    res = {"chrome_running": False, "debug_port_open": False, "chatgpt_url": None, "agent_browser": None}
    # Chrome 进程（tasklist 在中文 Windows 输出 GBK）
    try:
        out = subprocess.check_output(["tasklist"], stderr=subprocess.DEVNULL).decode("gbk", errors="ignore")
        res["chrome_running"] = "chrome.exe" in out.lower()
    except Exception:
        pass
    # 调试端口
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json/list", timeout=2) as r:
            tabs = json.loads(r.read().decode("utf-8"))
            res["debug_port_open"] = True
            res["chatgpt_url"] = next((t.get("url") for t in tabs if "chatgpt.com" in t.get("url", "")), None)
    except Exception:
        pass
    # agent-browser 版本（.CMD 需 shell=True）
    try:
        res["agent_browser"] = subprocess.check_output("agent-browser --version", shell=True, stderr=subprocess.DEVNULL, text=True).strip()
    except Exception:
        pass
    res["ready"] = res["debug_port_open"] and res["agent_browser"] is not None
    res["next_step"] = ("执行 `agent-browser connect 9222` 接管已登录 ChatGPT" if res["ready"]
                        else "先执行 launch-cmd 给出的命令，以调试端口重启 Chrome 并保持登录态")
    return res


def launch_cmd():
    return (
        "# 1) 完全关闭现有 Chrome（否则调试端口不生效；登录态保存在用户数据目录，不会丢失）\n"
        "# 2) 用原用户数据目录带调试端口启动：\n"
        'chrome.exe --remote-debugging-port=9222 --user-data-dir="%LOCALAPPDATA%\\Google\\Chrome\\User Data" https://chatgpt.com\n'
        "# 3) 再执行：python scripts/gpt_bridge.py check  确认 debug_port_open=true\n"
        "# 4) 接管：agent-browser connect 9222"
    )


def cmd_template(action):
    tpl = {
        "connect": "agent-browser connect 9222",
        "snapshot": "agent-browser snapshot -i",
        "open_chatgpt": "agent-browser open https://chatgpt.com",
        "upload": "agent-browser upload <文件输入框@ref> <图片1.png> <图片2.png> ...",
        "send": "agent-browser fill <输入框@ref> \"<提示词>\" && agent-browser press Enter",
        "wait": "agent-browser wait --load networkidle  # 或等待生成完成的文本/元素",
        "screenshot": "agent-browser screenshot <保存路径.png>",
        "download": "agent-browser download <下载链接@ref> <目标路径.png>",
        "close": "agent-browser close",
    }
    return tpl.get(action, "未知 action，可选：" + ", ".join(tpl.keys()))


def main():
    if len(sys.argv) < 2:
        print(json.dumps(check(), ensure_ascii=False, indent=2))
        return
    arg = sys.argv[1]
    if arg == "check":
        print(json.dumps(check(), ensure_ascii=False, indent=2))
    elif arg == "launch-cmd":
        print(launch_cmd())
    elif arg == "cmd" and len(sys.argv) >= 3:
        print(cmd_template(sys.argv[2]))
    else:
        print("用法: check | launch-cmd | cmd <action>")


if __name__ == "__main__":
    main()
