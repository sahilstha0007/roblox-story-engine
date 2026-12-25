# Tutorial: from nothing to your first video

Follow these steps in order. Each one says **what to do** and **what you'll see**. The whole thing takes about
20-30 minutes, and most of that is waiting.

**You need:** a Windows or Mac computer, internet, and a Claude Pro plan (or higher).

---

## Part 1: Get Claude (5 min)

**Step 1. Get a Claude plan**
- Go to **claude.ai**, sign up or log in, and pick **Pro** (or higher). Pro includes Claude Code, which is what
  runs this.

**Step 2. Install the Claude app**
- Go to **claude.ai/download** and download the app for your computer.
- Open the file and install it like any other app. Then open it and sign in.

You'll see the Claude app with a chat box.

---

## Part 2: Get the Town Story Engine (2 min)

**Step 3. Download it**
- Go to the GitHub page for this project (link in the video description).
- Click the green **Code** button, then **Download ZIP**.

**Step 4. Unzip it**
- Open your **Downloads** folder.
- Right-click the ZIP file, then click **Extract All**, then **Extract**. (On Mac, just double-click it.)
- Drag the folder that appears onto your **Desktop** so it's easy to find.

You'll see a folder with files like `README.md`, `make_video.py` and a folder called `assets`.

> Tip: if you open the folder and there's another folder inside with the same name, use the inside one, the one
> that has `README.md` in it.

---

## Part 3: Set it up (10-20 min, mostly waiting)

**Step 5. Open the folder in Claude**
- In the Claude app, click **Code** (near the top left).
- Choose a folder for your project and pick the **town-story-engine** folder on your Desktop.

You'll see a new session in that folder, with a message box at the bottom.

**Step 6. Ask Claude to set you up**
- Type: **`set me up`** and press **Enter**.

Claude says hi and starts checking your computer. You'll see it list things like Python, FFmpeg and Blender, each
with **OK** or **MISSING**.

**Step 7. Say yes when Claude asks**
Claude asks your permission before it runs things on your computer. When you see a box asking to **allow** a
command, click **Allow** (or "Yes"). This happens a few times.

Claude installs what's missing for you:
- **Python packages:** small helper tools (about 1 minute).
- **FFmpeg:** glues the picture and the sound into a video (about 1 minute).
- **Blender:** the free 3D program that draws the video. It's big, so give it 3-5 minutes.

If Windows pops up **"Do you want to allow this app to make changes to your device?"**, click **Yes**.

> **If Claude says "close Claude and open it again":** that's normal right after installing something. Close the
> Claude app completely, open it again, open the same folder (Step 5), and type **`continue setup`**.

**Step 8. Pick a voice**
Claude asks which narrator voice you want:
- **Microsoft voice:** free, no account. *Pick this one if you're not sure.*
- **Kokoro:** free, works without internet (one 340 MB download).
- **ElevenLabs:** the most realistic voices; free plan with about 10 minutes a month, then paid.

Just answer in the chat, like *"the free one"* or *"a girl's voice"*.

**Step 9. The test video**
Claude makes a short test video to check everything works. It takes 1-5 minutes.

When it's done, Claude tells you: **YOUR TEST VIDEO IS READY** and where it is:
`town-story-engine` > `bounce` > `clips` > `demo` > **`out.mp4`**

Open it! It's a 10-second clip: Leo falls over every time someone says his name.

**Setup is done. You only do Part 3 once.**

---

## Part 4: Make your own video

**Step 10. Tell Claude your idea**
Type something like:

> Make a 45 second video: In this town, every time you lie, your nose grows.

Or:
- *"Give me 3 video ideas"*: Claude pitches ideas and you pick one.
- *"Here's my script: ..."*: paste your own script, and Claude uses your exact words.

**Step 11. Approve the script**
Claude writes the script and shows it to you. Read it and answer:
- *"Looks good, make it"*, or
- *"Make the ending funnier"* / *"Use Mia instead of Zoe"*, or anything else you want changed.

**Step 12. Wait while Claude builds it**
Claude does everything itself and tells you what it's doing:
1. Picks the characters and places.
2. Plans every shot.
3. Makes the narrator voice.
4. Checks for problems (people overlapping, faces hidden...) and fixes them.
5. Makes a quick preview and looks at it.
6. Draws the full-quality video. **This is the slow part: about 5-30 minutes** depending on the length and your
   computer.

Keep clicking **Allow** when it asks.

**Step 13. Get your video**
Claude tells you where it is: `bounce` > `clips` > `<your video's name>` > **`out.mp4`**.
It's 1080x1920 (vertical), ready to upload to YouTube Shorts, TikTok or Reels.

> Claude can see the pictures but can't hear the sound, so **listen to it yourself**. If something sounds off,
> just tell Claude.

---

## Extras (just ask Claude)

| you want... | type this |
|---|---|
| a new character | *"Make a new character: a gym coach with a beard and a red shirt"* |
| to see all characters | *"Show me the characters"* (or open `assets/cast_lineup.jpg`) |
| a different narrator | *"Use a deeper voice"* / *"Use a British voice"* / *"Switch to Kokoro"* |
| your own music | Download a free instrumental (YouTube Audio Library or pixabay.com/music), then *"Add this music to my video"* and tell Claude where the file is |
| a change to a finished video | *"Make the first shot closer"*, *"Change the last line to..."* |

---

## If something goes wrong

Tell Claude what happened in normal words (*"it says Blender was not found"*). It knows the usual fixes.

| problem | fix |
|---|---|
| Claude doesn't know the commands, or acts like it's in the wrong place | You opened the wrong folder. Open the one with `README.md` inside (Step 5). |
| "Blender was not found" after installing it | Close the Claude app completely, open it again, and type *"continue setup"*. |
| "No voice could be made" | Check your internet, or say *"switch to the Kokoro voice"*. |
| The computer gets really slow while rendering | Say *"render with fewer jobs"* (Claude sets `render_jobs` to 1). |
| It asks for your Roblox password or cookie | **It never should. Never give those to anyone.** For Roblox clothes, use the free API key in CHARACTERS.md. |
