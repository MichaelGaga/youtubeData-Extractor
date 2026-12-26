# YouTube Data Extractor

A Windows app for people who follow YouTube channels but don't have time to watch every video.

![Pull videos](docs/pull-videos.png)

1. Paste one or more channel links and pick the dates.
2. Tick the videos and past live streams you want.
3. Type what the AI should do with each transcript, or bring back an old one with **Past prompts**, then press **Read the ticked videos**.

A page opens in the app with the answers, and stays under **Finished pages** until you press **Delete** on it. Every line links to the moment in the video, and the full transcript is one click away. If you tick *Also sort picks, results and news by fight*, it also groups what was said under each fight and marks anything it couldn't find in the transcript.

## Get it

Download the installer from the [Latest release](../../releases/tag/latest) and run it. No admin password needed. The app checks that page each time it opens and offers **Update now** when there is something newer.

The installer isn't signed, so Windows may say it doesn't recognise it: press **More info**, then **Run anyway**.

## You also need

An AI to read the transcripts. Pick one of these under **Which AI**:

- **Your own:** [Ollama](https://ollama.com) with a model pulled, on this PC or another one on your network. If it's on another PC, turn on *Expose Ollama to the network* in its settings. Free, and nothing leaves your network.
- **Online, with your API key:** OpenRouter, Google Gemini, Groq, OpenAI, Claude, Mistral, DeepSeek, Grok, Together AI or Cerebras. **Get a key** opens the page that makes one. The transcript is sent to that service, and it bills your account if the model isn't free. On Windows the key is stored locked to your Windows login.
- **Anything else:** pick **Other** and type its address, for LM Studio or any service that answers like OpenAI does. The key is optional.

## Good to know

- It reads captions only, and never downloads the video. A video with no captions is listed as such.
- YouTube's terms don't allow automated tools without its permission, and it may block you for a while if you pull a lot in one go. Use it for a handful of videos at a time.
- Transcripts, pages and settings stay on your PC in `.youtube-data-extractor` in your home folder. Updating or uninstalling never touches them.

## Working on it

```
python -m pip install -r requirements.txt pytest
python run.py
python -m pytest
```

Every push to `main` tests the app, builds it, installs, opens and uninstalls it on a clean Windows PC, then replaces the Latest release. The *Full run* workflow goes further: it uses the installed app with real clicks, a real channel and a small real model. Start it by hand, or push to a `full-run/` branch. Every Monday, *Fresh YouTube reader* looks for a newer yt-dlp, tests the app with it and releases it by itself. Raise `__version__` in `extractor/__init__.py` each time, or installed copies won't see the update.
