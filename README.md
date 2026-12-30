<div align="center">

<img src="docs/images/dragon.gif" width="420" alt="The Hype dragon curls up into a ring of blue energy while it works, and turns back when it is done">

# Hype

**A small pixel dragon that sits on your Windows desktop and operates your PC when you ask, by voice or by typing.**

[**⬇ Download Hype-Setup.exe**](https://github.com/Shadhin-f/hype/releases/latest/download/Hype-Setup.exe) · [Install](#install) · [How to use it](#how-to-use-it) · [Privacy](#what-leaves-your-pc) · [Full guide](docs/GUIDE.md)

Windows 10 / 11, 64-bit · works with your Claude or ChatGPT plan · no API key

</div>

---

> "Hey Hype, open Paint and draw a nice house with a door, two windows and a red roof, a yellow sun and a tree next to it."

![Hype has drawn a house, a sun and a tree in Paint, and shows its finished to-do list](docs/images/paint.png)

That took 22 seconds. Hype sees the window, plans the whole way at once, and then moves the mouse, types and presses keys like you would. Where there is a quicker way, such as a command or a shortcut, it takes that instead.

## What it can do

- **Work in any program or website:** open apps, search, fill in forms, write posts, draw, make folders and files, change settings.
- **Listen while it works.** Say "not that one, the blue one" and it changes course. Ask for something else and it does that in between, then goes on. Nothing on the list is dropped.
- **Do several things at once.** It can read a web page on the side while it is already writing the text that needs it.
- **Remember.** Tell it about your projects and people, and it keeps them in a mind map on your PC.
- **Ask first.** It needs a yes before it sends, posts, deletes for good or pays.

<table>
<tr>
<td width="50%"><img src="docs/images/flow-chart.png" alt="Three boxes, Idea, Build and Ship, joined by arrows"><br><sub>"Draw a small flow chart on this board: Idea, Build and Ship, with arrows." 10 seconds.</sub></td>
<td width="50%"><img src="docs/images/post.png" alt="A welcome post with rules, written into the box of a group page"><br><sub>"Read the Python code of conduct and write a welcome post for a new group that fits it." 25 seconds, and not published.</sub></td>
</tr>
</table>

## Install

### 1. Have Claude or ChatGPT on your PC

Hype thinks with the plan you already have. You need **one** of these:

| | What to install | How to sign in |
|---|---|---|
| **Claude** (Pro or Max) | [Claude Code](https://code.claude.com/docs/en/setup). In PowerShell: `irm https://claude.ai/install.ps1 \| iex` | open PowerShell, type `claude`, follow the steps |
| **ChatGPT** (a plan that includes Codex) | [Codex](https://developers.openai.com/codex) or the ChatGPT app for Windows | open it and sign in |

With both, you can mix them.

### 2. Install Hype

1. Download [**Hype-Setup.exe**](https://github.com/Shadhin-f/hype/releases/latest/download/Hype-Setup.exe) (about 71 MB) and open it.
2. Windows may say **"Windows protected your PC"**, because the installer is not signed with a paid certificate. Click **More info**, then **Run anyway**. To be sure that the file is the right one, compare it with the SHA-256 on the [release page](https://github.com/Shadhin-f/hype/releases/latest): `Get-FileHash Hype-Setup.exe`.
3. Click through the setup and leave **Start Hype** ticked. It needs no administrator rights and brings everything along, its own Python too.

The dragon now sits at the bottom right of your screen.

### 3. Check that it is ready

Right-click the dragon and choose **Dashboard**. Claude or ChatGPT should say that you are signed in. If you signed in just now, press **Look again**.

![The dashboard: Claude and ChatGPT are signed in, and each job has a model](docs/images/dashboard.png)

### 4. Turn on your voice (optional)

Right-click the dragon and tick **Always listen for "Hey Hype"**. The first time it asks before it downloads a free speech model (145 MB). Speech is recognised on your PC.

## How to use it

| Do this | To |
|---|---|
| **Click the dragon**, type, press Enter | give it a task by typing |
| Say **"Hey Hype, open YouTube and search for lofi music"** | give it a task by voice |
| Press **Alt+H** and speak | talk without saying its name |
| Just talk while it works: **"a bit bigger"**, **"the other one"** | guide it |
| **"When you are done, open my mail"** | add something to the end of its list |
| Say **"stop"** | end everything at once |
| Press **Ctrl+Alt+S** | stop and lock its hands, and unlock them again |
| Say **"wait"**, and later **"continue"** | let it pause |
| Say **"yes"** or **"no"** | answer when it asks before sending, deleting or paying |
| Use your mouse or keyboard | it waits, and goes on about a second after you stop |
| **Drag** / **stroke** / **right-click** the dragon | move it / pet it / open the menu |

**Good first tasks:** "open the calculator and work out 17 times 23", "make a folder called Ideas on my desktop", "turn the volume down a bit", "open Paint and draw a cat".

### What you see beside it

![The dragon with its answer, the finished steps, and the token count](docs/images/beside-the-dragon.png)

Its answer above, the steps of the task on the left with a tick for each finished one, and below them the tokens used, what they would cost at list price, and how much of your plan's week is left. While it works, the dragon turns into a ring of blue energy and your mouse pointer glows.

### The mind map

Right-click > **Mind map** shows live what it is doing, what it does on the side and which models are thinking:

![The mind map of a running task](docs/images/mind-map-now.png)

Say **"Hype, memorise that the Aurora project is due on 14 January and Maya does the art"**, and it keeps that. Later it knows what you mean by "Aurora":

![The mind map of a topic, with goal, people, deadline, files and style](docs/images/mind-map-topic.png)

Everything else, such as pop-ups, microphones and the menu, is in the [full guide](docs/GUIDE.md).

## How quick is it?

Seconds from the end of the request to the finished job, on one PC. Each number is the middle of two or three runs, so take them as a rough picture.

| Job | Claude | ChatGPT |
|---|---:|---:|
| Make a folder and a text file | 6.2 | 5.6 |
| A sum in the calculator | 7.5 | 7.7 |
| Fill in a web form | 19.1 | 9.3 |
| Draw a flow chart on a web whiteboard | 10.1 | 9.8 |
| Draw a house in Paint | 24.2 | 22.5 |
| Read rules online and write a post that fits them | 23.7 | 24.0 |

Two of ChatGPT's runs in these tests went wrong: it lost a small game and said it had won, and once a page stayed blank. **Look over what it did when it matters.**

## Safety

- It asks for a yes before it sends a message, posts, deletes for good, leaves unsaved work or spends money. Everything else it does without asking.
- It never fills in password fields, and never opens or reads password managers, terminals or windows with "bank" in the title. You can add more in `config.json`.
- The question comes from the program and not from the AI, so text on a web page cannot answer it. But it cannot tell voices apart: anyone in the room can say yes.
- The check goes by words such as "send" or "delete". A risky button with an unusual name, or in another language, can slip through.

## What leaves your PC

There is no server of Hype and nothing is collected. Hype talks to Anthropic (Claude) or OpenAI (ChatGPT) through your own account, and sends:

- your request, with a picture of the window in front, the names of its controls and the titles of other open windows
- more pictures of the window it works in, during longer tasks
- what it remembers that fits the request
- **while a task runs, for a minute after it, and while a question is open: the words of everything said near the microphone**, to tell your guidance from other talk
- the text of dialogs and notifications that pop up, to decide whether to offer help. Right-click > **Ask me about pop-ups** turns this off

Sound itself never leaves your PC. Passwords are cut out before anything is sent or written down, as far as they can be recognised. The [full guide](docs/GUIDE.md#privacy) has every detail.

## If something does not work

| What happens | What to do |
|---|---|
| "Nobody is signed in" | open PowerShell, type `claude` (or `codex`) and sign in. Then Dashboard > **Look again** |
| It does not hear you | right-click > tick **Always listen**, and pick your microphone under **Microphone**. Check that Windows lets desktop apps use it: Settings > Privacy & security > Microphone |
| Alt+H does nothing | another program has taken it. Right-click > **Shortcut to talk** shows which one Hype uses |
| It is slow, or your plan runs out quickly | right-click > **Thinking**, and let the helper work alone |
| It cannot click in one program | that program probably runs as administrator. Windows does not let Hype reach those |
| The dragon is gone | start **Hype** from the Start menu. If it does not come, `hype.log` in `%LOCALAPPDATA%\Programs\Hype` says why |

Still stuck? [Open an issue](https://github.com/Shadhin-f/hype/issues). Leave out private lines if you attach a log: `actions.log` holds what Hype typed.

**Update:** quit Hype, then run the new installer. Your settings and its memory stay.

**Remove:** Windows Settings > Apps > Hype > Uninstall. It asks whether to delete what Hype remembers as well.

## Run it from source

You need Windows and Python 3.10 or newer.

```powershell
git clone https://github.com/Shadhin-f/hype.git
cd hype
.\Start-Hype.cmd
```

The first start sets up its packages in `%USERPROFILE%\.fastpc`.

| Folder | What is in it |
|---|---|
| `pet/` | the dragon: how it looks, listens, plans and remembers |
| `fastpc/` | its hands and eyes: the PC tools it gives to Claude Code or Codex |
| `tests/` | the tests. `python tests/test_app.py` needs no AI and no microphone |
| `installer/` | `python installer/build.py` builds `Hype-Setup.exe` (needs Python 3.10 and NSIS 3) |

## License

[MIT](LICENSE). The installer also carries software by others, listed in [THIRD-PARTY.md](THIRD-PARTY.md).

Hype is an independent project. It is not made or endorsed by Anthropic or OpenAI. "Claude" and "ChatGPT" are their trademarks.
