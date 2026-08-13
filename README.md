<div align="center">

# 🗄️ vault-guard

### Lock a folder. Guess wrong, and it's gone.

A small borderless window (same look & feel as usb-lock) where you pick a folder, lock it with AES-256, and unlock it later with a password. Guess wrong too many times and the still-encrypted archive gets uploaded to your own Discord webhook, then permanently deleted locally.

[![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20Linux-blue)](#)
[![Python](https://img.shields.io/badge/python-3.9%2B-yellow)](#)
[![Encryption](https://img.shields.io/badge/encryption-AES--256-orange)](#)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

</div>

---

> ⚠️ **This is a duress/self-destruct tool.** By design, a wrong password (past `max_attempts`, default **1**) makes the local copy unrecoverable. If you forget your own password, you lose the local data too — the Discord backup stays AES-encrypted, so *you* can't casually recover it either unless you eventually remember the password. Raise `max_attempts` (e.g. `3`) if you're worried about typos, or keep it at `1` for maximum duress protection. Use at your own risk.

## Preview

<div align="center">

*One window: pick a folder, type a password, hit Lock or Unlock.*

</div>

- **Select Folder** → native folder picker
- Type a password → **Lock** (asks you to retype it to confirm) or **Unlock** (if a vault already exists there)
- A small log at the bottom shows exactly what happened

---

## ⚙️ Configuration

```bash
cp config.example.yaml config.yaml
```

```yaml
discord_webhook: "https://discord.com/api/webhooks/..."
max_attempts: 1
```

<details>
<summary><strong>🔗 Creating a Discord webhook</strong></summary>
<br>

1. Open your Discord server → **Server Settings** → **Integrations** → **Webhooks**
2. Click **New Webhook**, name it, pick the channel
3. Click **Copy Webhook URL** and paste it into `config.yaml`

</details>

---

## 🚀 Installation & Usage

```bash
git clone https://github.com/byt787/vault-guard.git
cd vault-guard
python -m venv .venv
```

<table>
<tr><th>Windows</th><th>Linux</th></tr>
<tr>
<td>

```powershell
.venv\Scripts\activate
pip install -r requirements.txt
```

</td>
<td>

```bash
source .venv/bin/activate
pip install -r requirements.txt
```

</td>
</tr>
</table>

### Run it

```bash
python -m vault_guard.app
```

1. Click **Select Folder** and pick the folder you want to protect. (Already have an orphaned `.vault` file lying around? Click **"...or select a .vault file directly"** below the button instead.)
2. Type a password and click **Lock** — you'll be asked to retype it to confirm. The folder gets AES-256 encrypted into `<folder>.vault` and the plaintext folder is deleted.
3. Later, select the same location again, type the password, and click **Unlock** — the folder is restored and opened in your file browser.

If you enter the wrong password `max_attempts` times, the archive is uploaded to Discord (still fully encrypted) and then permanently deleted locally.

---

## 📁 Project Structure

```text
vault-guard/
├── vault_guard/
│   ├── app.py               # The GUI: select / lock / unlock, all in one window
│   ├── vault.py              # AES-256 encrypt/decrypt logic (pyzipper)
│   ├── discord_notify.py    # Sends the backup upload / alerts
│   ├── config.py            # Loads config.yaml
│   └── explorer.py          # Cross-platform "open this folder" helper
├── config.example.yaml
├── requirements.txt
└── LICENSE
```

---

## 🛡️ Security Notes

* The archive uses **AES-256** via `pyzipper` (`WZ_AES`), not the legacy weak ZIP encryption most tools default to.
* A wrong password is detected via the AES authentication tag **before** any data is extracted — no partial leakage on a bad guess.
* The Discord upload always happens **before** local deletion, and the uploaded file is still fully encrypted — so even if your Discord account were compromised, the vault contents stay protected as long as your password does.
* This is a personal, single-user tool. Don't point it at shared/critical files you can't afford to lose to a typo.

## 📄 License

MIT — see [LICENSE](LICENSE).
