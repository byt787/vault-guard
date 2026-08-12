<div align="center">

# 🗄️ vault-guard

### Lock a folder. Guess wrong, and it's gone.

AES-256 encrypts a folder into a single password-protected archive. Guess the password wrong too many times and the (still-encrypted) archive gets uploaded to your own Discord webhook as a backup, then permanently deleted locally.

[![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20Linux-blue)](#)
[![Python](https://img.shields.io/badge/python-3.9%2B-yellow)](#)
[![Encryption](https://img.shields.io/badge/encryption-AES--256-orange)](#)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

</div>

---

> ⚠️ **This is a duress/self-destruct tool.** By design, a wrong password (past `max_attempts`, default **1**) makes the local copy unrecoverable. If you forget your own password, you lose the local data too — the Discord backup stays AES-encrypted, so *you* can't casually recover it either unless you eventually remember the password. Keep `max_attempts` higher (e.g. `3`) if you're worried about typos, or lower (`1`) for maximum duress protection. Use at your own risk.

## How it works

```
┌─────────────┐   lock   ┌──────────────────┐
│ plaintext/   │ ───────▶ │ plaintext.vault  │  (AES-256, password-protected)
│  folder      │          │  (encrypted)     │
└─────────────┘          └──────────────────┘
                                  │
                          open + correct password
                                  ▼
                          folder restored, opened
                                  
                          open + WRONG password (x N)
                                  ▼
                     ┌─────────────────────────────┐
                     │ 1. upload archive to Discord │  (still encrypted)
                     │ 2. delete archive locally    │  (gone for good)
                     └─────────────────────────────┘
```

* **Locking** zips the folder with AES-256 encryption (`pyzipper`, `WZ_AES`) into `<folder>.vault`, then deletes the plaintext original.
* **Opening** shows a small password-entry window. Correct password → decrypts, restores the folder, opens it in your file browser. Wrong password → counted against `max_attempts`; once exceeded, the archive (**still fully encrypted** — no plaintext ever leaves your machine) is sent to your Discord webhook, then deleted.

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

### Lock a folder

```bash
python -m vault_guard.main lock "C:\Users\you\Secret"
```

You'll be prompted to set a password (typed twice, hidden input). The folder is encrypted into `Secret.vault` and the plaintext folder is deleted.

### Open a folder

```bash
python -m vault_guard.main open "C:\Users\you\Secret"
```

A small window pops up asking for the password:

* **Correct** → the folder is restored and opened in Explorer/your file manager.
* **Wrong**, `max_attempts` times → the archive is uploaded to Discord and permanently deleted.

---

## 📁 Project Structure

```text
vault-guard/
├── vault_guard/
│   ├── main.py             # CLI entry point: `lock` / `open` subcommands
│   ├── vault.py            # AES-256 encrypt/decrypt logic (pyzipper)
│   ├── gui.py               # Password-entry window (pygame)
│   ├── discord_notify.py   # Sends the backup upload / alerts
│   ├── config.py           # Loads config.yaml
│   └── explorer.py         # Cross-platform "open this folder" helper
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
