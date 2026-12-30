# Hype: the full guide

The short version, with pictures, is in the [README](../README.md).

**Start:** the Start menu, or the shortcut on the desktop. From source: double-click `Start-Hype.cmd`. It needs Claude Code (a Claude plan), or Codex or the ChatGPT app (a ChatGPT plan), signed in. With both you can mix them. There is no API key: Hype removes any it finds, so it can only use your plan.

After that it starts by itself when you sign in to Windows, and comes back within seconds if something closes it, such as an update. If it keeps failing it gives up after five times in ten minutes; `hype.log` then says why. Right-click > Quit ends it until you start it again or sign in. Right-click > Start with Windows turns the automatic start off.

`config.json`, `actions.log` and `hype.log` are in the folder Hype is installed in, normally `%LOCALAPPDATA%\Programs\Hype`.

## Use

| Do this | To |
|---|---|
| Say "Hype, open Paint" or "Hey Hype, open Paint" | give a command by voice, also while it works |
| Say "Hey Hype, open YouTube on Brave and search ..." | several tasks: each starts while you are still talking |
| Just talk while it works: "not that one, the blue one" | guide it, or change the plan |
| Say something new while it works | it does that in between, then goes on with the rest by itself. Nothing on the list is dropped |
| "When you are done, open my mail" | it goes to the end of the list, without disturbing the work |
| "Forget about the garden", "cancel that", "skip the ..." | the only way something leaves the list undone |
| Say "wait", later "continue" | the only time it needs to be told to go on |
| "Hey Hype, continue the poster" | take up an unfinished task, also after a restart |
| "Hey Hype, what are you doing?" / "what did you do?" | hear how far it is, or its latest bigger tasks |
| "Hey Hype, remember that I like dark backgrounds" | teach it a choice; "forget that ..." removes it |
| "Hey Hype, what do you remember about me?" / "forget everything" | see its memory / erase it, after a yes |
| Within a minute after a task: "a bit bigger", "the name is wrong" | change or add to what it just did, without its name |
| Say "yes" or "no" when it asks | allow or refuse sending, deleting for good, or paying |
| Say something else when it asks: "make it shorter", "who is it going to?", "first play some music" | it changes the thing and asks again, answers, or does the other task first |
| Answer when it asks about a pop-up | it deals with the pop-up; say nothing or "no" and it leaves it alone |
| Say "stop" ("okay stop", "stop doing that", "that's enough") | everything ends at once: the hands freeze on the first word |
| "Hype, memorise that the Aurora project is due on 14 January and Maya does the art" | put it into its mind map |
| "Hype, memorise this" | keep what is on the screen, or what was just done |
| "What do you know about Aurora?" / "show the mind map" | hear it / see it |
| "Show the dashboard", or right-click > Dashboard | choose which model does what |
| Click Hype | open or close the line for typing |
| Alt+H | talk without the name. If another program has taken it, Hype uses the next free one; right-click > Shortcut to talk shows and changes it |
| Use the mouse or keyboard while it works | it waits, and goes on about a second after you stop, in its own window |
| Ctrl+Alt+S | stop and lock the PC tools at once, and unlock them again |
| Drag / stroke / right-click Hype | move it / pet it / mind map, dashboard, recent messages, voice, thinking, size, quit |

**The wave.** When Hype starts working a wave runs from the dragon over all screens and everything on them sways for a moment; when it is done or stopped, the wave runs back. In between nothing is on the screen. It is left out during games that have the whole screen for themselves. Right-click > Wave over the screen turns it off.

**What you see.** Replies and questions pop up over the dragon and fade; clicks go through them. Moving bars beside the dragon mean it takes commands without its name: while it works, and for a minute after each task. While Hype works, the dragon curls up into a swirling ring of blue energy, and turns back when it is done or asks you something. The mouse pointer glows in the same blue, a small ring of light glides along with it while Hype has the mouse, and every click sends out a wave of light. Your own pointer comes back when the work is over; nothing is changed in Windows' settings. Hype never speaks aloud.

**To-do list.** A request with several parts shows as small blue pills beside the dragon: a ring for what is open, a glowing one for what it is doing, a hook for what came in between, a tick for what is done. The list appears as you speak and changes when you add or change something. If the model leaves something out of its list, it stays on yours, and Hype is reminded of it before it may finish.

**Mind map.** Right-click > Mind map shows what is going on right now, live: the task in the middle, and round it the to-do list, what is being read or written on the side, what you added, what it uses from its memory, and which models are thinking. The other pages show what it remembers; click a topic to open it.

**Dashboard.** Right-click > Dashboard shows whether Claude and ChatGPT are installed and signed in, and lets you choose a model for each job: the planner, the helper, the second look and the listener. "All Claude" and "All ChatGPT" set all four. If you never choose, Hype uses Claude when Claude Code is installed, else ChatGPT.

ChatGPT models are asked for on their Fast service where Codex does not say that it uses more of the plan. For the big ones it does, so there it is a switch in the dashboard. With ChatGPT, GPT-6.1 Terra plans and acts, because it did the same jobs right in less than half the time of the strongest model; that one does the second look.

**Tokens and cost.** While Hype works, a small pill beside the dragon counts the tokens that all its models use for this work, and what they are worth where that is known (for ChatGPT it is not). The numbers come from Claude Code and Codex. The money is the list price: a plan is not charged per token, but the tokens do count towards the plan's limits. Most of them are usually read again from a cache, which is cheap. When the work is over, the pill also shows how much of your plan's weekly limit is left, as last reported; its dot turns amber below 15% and red below 5%. Work that is broken off can be missing from the price. Right-click > Tokens and cost shows today, the last 30 days and when the limits start anew, and turns the pill off.

**Pop-ups.** When a program opens a dialog or a Windows notification arrives, Hype reads it, asks one short question if it can help, and listens 25 seconds for the answer. It leaves out ads, codes, passwords and money, stays quiet during full-screen games, and stops asking about a program after you ignored it three times (until Hype restarts). Notifications are left out while Windows' Do Not Disturb is on. It cannot see pop-ups inside a web page unless you ask it to look. Right-click > Ask me about pop-ups turns this off.

**Whose words count.** With the bars on, sentences that start like a command are taken. While a task runs, everything else you say is checked by a small model (the listener) that lets guidance through and drops gossip. In the minute after a task it is the same. With the bars off, only its name counts: "Hey Hype", or "Hype" at the start of a sentence. A lone "Hi" can sometimes be mistaken for it.

## How it works on things

| Who | Does what |
|---|---|
| Your PC alone | clear commands: apps, websites, search, a song, volume, tabs, scrolling, windows, clicking something by name |
| The planner (Claude Opus) | decides everything else: plans the whole way at once, with a plan B and C that start the moment the first one fails |
| The helper (Claude Sonnet) | acts where the screen is not known beforehand: looks, picks, clicks, waits, and hands back to the planner if a decision is missing |
| The second look (Claude Opus) | in longer tasks: checks in the background whether this is the right way, and corrects the first one |

The names in brackets are what it uses with Claude unless you choose others in the dashboard.

As soon as it hears its name, and again in the short pause at the end of your sentence, Hype looks at the window in front, so the planner starts with the picture and the names of the controls. That look stays on this PC unless a request follows. It takes the quickest way that is certain: a command where there is one (making folders and text files, copying, moving, zipping, opening a folder, a page or a Windows setting), then a shortcut, then the mouse. If one way fails, the next one starts at once from where the first stopped. Places that the helper has found once are remembered (`places.json` in `.fastpc` in your user folder) and used again without looking, if they still look the same. When nothing on the screen will move, as in drawing or in a form, the planner sends a whole run of clicks, drags and keys at once and they are done without waiting in between, several a second. It can also press and hold keys, alone (up to 30 seconds) or while it clicks and drags. They are let go when the plan ends, however it ends, and when you touch the PC.

**Where its speed comes from.** What does not depend on each other is done at the same time. For a post in a group with rules, it reads the rules on the side while the post is already being written and the group is being opened; when the rules are there, the post is corrected before it is used. Nothing that sends, deletes or pays is ever done ahead of its turn. Reading on the side works for public web pages; what needs your login is read from the window.

The planner writes a longer plan in several parts, and each part runs as soon as it is completely written, while it is still writing the next one. If a part fails, or you say stop, the parts after it are not run. After a click, Hype waits for the text it expects instead of a fixed time; where it has no such sign it still waits until the screen is calm. Right before a click it checks once more that the button is still where it was. The models cannot watch a live video of the screen through these logins, so it still works in steps and not like a continuous stream.

The planner has to declare a longer task finished; if it stops half way, or things on the list are still open, it is told to carry on, up to twice.

The strongest models use up your plan fastest, and the second look adds to it. Choosing smaller ones in the dashboard, or right-click > Thinking > the helper alone, is the thrifty way.

Right-click > Size makes Hype smaller or bigger.

Voice needs one free 145 MB speech model. Hype asks before downloading it. Speech runs on an NVIDIA card if the libraries that come with Ollama are found (`nvidia_folders` in `config.json`), otherwise on the processor, which is slower.

## Memory

Four files in `.fastpc\memory` in your user folder, on this PC only:

- `tasks.json`: longer tasks with your guidance and how far they are, so that they can be taken up again. When a task is finished only a short title stays, for 30 days; unfinished ones fade after 14.
- `choices.json`: lasting choices, such as "Uses Brave for websites" or how a name is spelled (which also helps it to hear that name). A choice counts once it has shown twice, or when you say it as a rule. What you say at the moment always wins.

- `map.json`: the mind map of what you told it to memorise: topics such as a project or a person, with branches, facts and links between them. When a request touches a topic, also by another name for it, the planner gets that topic with it. Later changes replace what they contradict. It holds what you asked for, so also a phone number or an address if you say so.
- `usage.json`: how many tokens were used per day and what they are worth, for 60 days. Only numbers.

**Passwords are never kept.** They are cut out on this PC before anything is written or sent: from the memory, from `actions.log`, and from what you say or type to Hype, which reaches the model as "•••". This goes by words such as password, PIN, code or key and by how a password looks, so say the word "password" with it; a bare unusual one could slip through.

Ordinary commands and sentences are not kept in the choices, nor numbers, addresses or anything that looks private. The listener picks out the choices in a quiet moment after a task, and the choices go to the planner with your requests. Right-click > Memory shows the map and every line, erases single ones, or turns it off.

## Safety

- Needs a spoken yes before it sends a message, posts or comments, deletes something for good, leaves a page with unsaved changes, or spends money. The words are `confirm_words` in `config.json`. If listening is off, a Windows pop-up asks instead. Everything else it does without asking, installing and submitting forms included.
- The question comes from the program, not from the model, so text on a web page cannot answer it. It cannot tell voices apart: anyone in the room can say yes.
- Never opens or reads the apps in `config.json` (password managers, terminals, the Claude app), nor windows with "bank" in the title.
- Never fills in password fields.
- If Hype is closed by force or crashes, the model and its hands stop at once. What it had opened for you stays open.
- Long texts go into Notepad in one piece, because Notepad mixes letters up when they come quickly. If another program does that too, Hype notices and puts the text right.
- File commands work only in your own folders (Documents, Desktop, Downloads and so on) and on other drives, never in Windows, program or hidden folders or on the network. They never overwrite a file and never touch files that look like passwords or keys; putting something in the recycle bin needs a yes.
- Reading on the side opens only public web addresses, without your logins.
- ChatGPT models run through Codex with its own tools switched off: they can use Hype's tools and nothing else.
- Writes each action to `actions.log`, including the text it typed, without passwords. Lines older than 7 days are removed when Hype starts.

The word check is a safety net, not a guarantee: it cannot recognise a risky button that has an unusual name or is in another language. Watch it on anything important.

## Privacy

Speech is recognised on this PC and sound is never saved or sent. Sent under your account to whoever makes the models you chose, Anthropic (Claude) or OpenAI (ChatGPT):

- your commands, with a picture and the control names of the window in front, and the titles of other open windows
- in longer tasks, further pictures of the window it works in, for the planner, the helper and the second look
- your choices, the titles and progress of earlier tasks, and the topics of the mind map that fit (see Memory)
- what you tell it to memorise; for "memorise this" also a picture and the names of what is on the screen
- **while a task is running, for a minute after it, and while a question is open, the words of everything said near the microphone**, to tell guidance from gossip
- the text of dialogs and Windows notifications that pop up, to decide whether to offer help. What looks like a code, a password or money is dropped on this PC first, by its words, so an unusual one may slip through

Blocked windows (such as password managers) are left out. Otherwise, talk that is not a command is dropped on this PC. Turn listening off by right-clicking Hype.

It listens on all connected microphones at once and follows the one your voice is clearest on. Microphones may come and go, for example when Discord or a headset connects. A Bluetooth microphone is used only if it is Windows' default input or the only one, because using it makes music on that headset sound worse. Right-click > Microphone picks a single one instead. To ignore videos and music, it also reads what the PC is playing (in memory only, never saved or sent) and removes that from what the microphone hears.

## Parts

- `fastpc/` PC tools (`look`, `act`, `see`), served to Claude Code or Codex over MCP; `models.py` (which models there are and who does what), `gpt.py` (lets Codex speak like Claude Code), `side.py` (reading and writing on the side), `files.py` (file commands)
- `pet/` the dragon: `anims.py` moves, `props.py` objects, `dragon.py` drawing, `pixels.py` pixel look, `orb.py` the energy ring, `dashboard.py`, `chat.py` (the line for typing), `popup.py`, `glass.py` (their look and movement), `wave.py`, `bars.py`, `todo.py` (the pills), `spent.py` (tokens and cost), `notice.py` (pop-ups), `keeper.py` (starts Hype again), `autostart.py`, `pointer.py`, `voice.py`, `hands.py` (instant commands), `clauses.py` (splits speech into tasks), `echo.py` (microphones, and the PC's own sound), `memory.py`, `recall.py` (its window), `brain.py`
- `tests/` `test_typing.py` (does every letter arrive in Notepad), `test_models.py` (which models are chosen), `test_replies.py` (no part of a plan runs after a failure or a stop), `test_pointer.py`, `test_spent.py`, `test_real.py paint|calc|form|board|game|stop|post|between|both|files` (real jobs, one at a time; `HYPE_WITH=claude` or `chatgpt`), `test_side.py` (side work and file commands, in a throw-away folder), `test_map.py` (the mind map, on your plan), `test_private.py` (passwords), `test_voice.py` and `test_app.py` (no hardware), `test_judgement.py` (uses your plan, no PC tools), `test_live.py` (practice window), `test_speech.py` (real recogniser, no microphone), `test_echo.py --words` (tells you from the PC's sound), `test_room.py --real` (several microphones), `test_memory.py --learn` (what is kept), `test_hands.py` (the helper acts on an unknown page), `test_gossip.py` (guidance or gossip, answers, offers), `test_notice.py --real` (a test dialog and notification), `test_keeper.py`, `test_eyes.py` (the helper finds things), `test_browser.py` and `test_everyday.py` (a throw-away Brave window), `test_claude.py` (Calculator), `test_deep.py` and `test_switch.py` (draw in Paint, the second with a change half way), all on your plan, `render.py out.png 40 3` (picture of all moves)
