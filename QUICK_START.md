# Download and run the chatbot

This is a source package, not a standalone executable. You need Python 3.12, an internet connection, and your own Groq API key. No Git installation is needed to run the extracted app.

## Windows

1. Download the `elden-ring-lore-chatbot-*.zip` package from the repository's Releases page.
2. Extract the entire ZIP into a folder. Do not run the launcher from inside the ZIP viewer.
3. Install Python 3.12 with the Windows Python launcher if it is not already installed.
4. Double-click `start_local.bat`. It installs dependencies and creates a local `.env` file from `.env.example`.
5. Open `.env` in a text editor and replace `your-groq-api-key` with your own key. Keep this file private.
6. Run `start_local.bat` again and open **http://localhost:8000**. Wait for **Archive ready**.

The first setup downloads dependencies and the embedding model, so allow extra time and disk space. Keep the server window open while using the chatbot. Press Ctrl+C to stop the main server.

## What is included?

- The FastAPI backend and custom web interface.
- Two PDF lore archives, artwork, avatars, and background music.
- Source code, tests, original academic notebooks, and detailed RAG documentation.
- Windows launchers, optional voice setup scripts, and a text-chat Dockerfile.

The notebooks remain available as academic reference material; they are excluded from GitHub's language statistics.

## What must I supply?

- **Your own Groq API key.** No credentials are bundled.
- **Optional character voice models.** Ranni/Melina `.pth` and matching `.index` files are not bundled. Text chat and character behavior work without them. See the README for model paths, Windows speech requirements, and `setup_voice.bat` instructions.

Local Python environments, downloaded RVC runtimes, generated audio, and personal chat history are not included. The launcher creates a fresh main environment. Saved chats are kept in each visitor's browser.

## Other systems and documentation

Linux and macOS can run text chat using the manual Python setup in [README.md](README.md). Ubuntu can run the separate Piper/RVC voice container; follow [AWS voice setup](docs/AWS_VOICES.md). Character model weights must be supplied separately.

- [Full setup, features, configuration, and limitations](README.md)
- [Detailed RAG architecture](docs/RAG_ARCHITECTURE.md)

## Verify the download

Download `SHA256SUMS.txt` from the same release. On Windows, run:

```powershell
Get-FileHash .\elden-ring-lore-chatbot-*.zip -Algorithm SHA256
```

Compare the resulting hash with the value in `SHA256SUMS.txt`.

The repository and its release assets are private: recipients need access to the repository to download them from GitHub. Third-party assets retain their owners' rights; this source package does not grant redistribution rights.
