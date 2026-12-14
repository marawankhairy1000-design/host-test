# app.py
import os
import sys
import json
import asyncio
from flask import Flask, render_template, request, jsonify
from discord_bot import verify_discord_signature, handle_discord_interaction

app = Flask(__name__)


# ---------- الواجهة ----------
@app.route("/")
def index():
    return render_template("index.html")


# ---------- تنفيذ الكود عبر Vercel Sandbox ----------
async def _run_in_sandbox(lang: str, code: str, timeout: int = 10):
    """
    يشغّل الكود داخل Vercel Sandbox (Python أو Node.js).
    """
    from vercel import sandbox

    async with sandbox.create_sandbox() as box:
        if lang == "python":
            filename = "main.py"
            cmd = "python"
            args = [filename]
        else:  # node
            filename = "main.js"
            cmd = "node"
            args = [filename]

        # رفع الكود إلى داخل الساندبوكس
        await box.fs.write_text(filename, code)

        # تشغيل الكود مع مهلة
        try:
            result = await box.run_command(
                cmd,
                args,
                capture_output=True,
                check=False,
                kill_after=timeout,
            )
        except Exception as e:
            return {"error": f"فشل التشغيل: {e}"}

        stdout = result.stdout.decode(errors="replace") if result.stdout else ""
        stderr = result.stderr.decode(errors="replace") if result.stderr else ""
        return {
            "stdout": stdout,
            "stderr": stderr,
            "exit_code": result.exit_code,
        }


def run_in_sandbox(lang: str, code: str, timeout: int = 10):
    """غلاف متزامن لـ Flask."""
    return asyncio.run(_run_in_sandbox(lang, code, timeout))


@app.route("/api/run/python", methods=["POST"])
def run_python():
    data = request.get_json(silent=True) or {}
    code = data.get("code", "")
    if not code.strip():
        return jsonify({"error": "الكود فارغ"}), 400
    result = run_in_sandbox("python", code)
    if "error" in result:
        return jsonify(result), 500
    return jsonify(result)


@app.route("/api/run/node", methods=["POST"])
def run_node():
    data = request.get_json(silent=True) or {}
    code = data.get("code", "")
    if not code.strip():
        return jsonify({"error": "الكود فارغ"}), 400
    result = run_in_sandbox("node", code)
    if "error" in result:
        return jsonify(result), 500
    return jsonify(result)


# ---------- Discord Interactions Endpoint ----------
@app.route("/api/discord/interactions", methods=["POST"])
def discord_interactions():
    signature = request.headers.get("X-Signature-Ed25519", "")
    timestamp = request.headers.get("X-Signature-Timestamp", "")
    raw_body = request.get_data(as_text=True)

    if not verify_discord_signature(signature, timestamp, raw_body):
        return jsonify({"error": "Invalid signature"}), 401

    payload = json.loads(raw_body)
    response = handle_discord_interaction(payload)
    return jsonify(response)


# ---------- Keepalive (Cron) ----------
@app.route("/api/keepalive")
def keepalive():
    return jsonify({"status": "alive", "service": "marawan-host"})


if __name__ == "__main__":
    app.run(debug=True, port=5000)
