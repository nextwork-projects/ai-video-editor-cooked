# Changelog

What changed for every user, newest first.

## ai-editor 2.7.72, creator-teardown 2.7.72 (2026-12-25)
- cooked. opens on your phone. Turn on Settings > Open on your phone, scan the QR code with your phone's camera, then tap Share and Add to Home Screen: cooked. sits on your home screen with the pan icon and opens full screen, like an app. Watch a draft and leave notes from the phone; the editor itself still runs on your computer, which has to be awake. It goes through Tailscale (install it on both and sign in as the same person), so only your own devices reach it: never the Wi-Fi, never the internet, not other people on a shared tailnet, and the link's key is still needed. Or run `python lib/ai_editor/phone.py on` for the link and QR code in the terminal; `phone.py off` turns it off.
- On a phone, the home page's sidebar is a tab bar along the bottom, and tapping into a note no longer zooms the page.

## ai-editor 2.7.67, creator-teardown 2.7.67 (2026-11-28)
- The window title and the Making count only count videos a Claude is working on. Before, every unfinished folder in edits/ counted ("Making 38" with nothing running). Videos nobody is on now say Stopped.
- cooked. has an app icon. Setup puts cooked. in ~/Applications on a Mac: double-click it and the editor opens in its own window, with the pan icon in the Dock (right-click it, Options, Keep in Dock). A second click brings the window back instead of opening another. Open several cooked. pages at once as tabs: New Tab (⌘T) or the + in the tab bar, New Window (⌘N), and a video's editor opens as a new tab. Drag a tab out to make it its own window; Window > Merge All Windows puts them back together. The page keeps running after you close the window, and links to other sites open in your browser. On Linux, cooked. is in the applications menu.
- With the Claude desktop app installed, Settings has "Each video opens in": Claude app or Terminal. On Claude app, every video you add gets its own session in the Claude app instead of a Terminal window. If no Claude app session is listening, one opens with the prompt typed in; press Enter and it starts a session for each video. The default follows where you opened the editor. Without the app, nothing changes: each video opens in Terminal.

## ai-editor 2.7.66, creator-teardown 2.7.66 (2026-11-28)
- A sound's wave on the timeline scales with its volume: half volume, half height. Dragged to silence, the wave is gone. Before, it shrank on a gentle curve, so a quiet clip still looked loud, and a muted clip still showed a line.

## ai-editor 2.7.65, creator-teardown 2.7.65 (2026-11-28)
- Claude checks every draft before it reaches you. Seven checks run on the rendered video: text and pictures inside the safe zone, nothing over your face, no black, flashing or frozen frames, one clean audio track as long as the video with no clipping, no picture shown twice, captions at your size, and your saved settings (zooms a minute, zoom kind, pause length). A draft that fails one is fixed and rendered again before you see it. Under each draft the page says "7 of 7 checks passed", or which check Claude skipped and why.

## ai-editor 2.7.64, creator-teardown 2.7.64 (2026-11-28)
- Pick a style is one page of style cards, each with a real still from a past edit. One pick sets the cut, captions, title, layout, visuals and sound. Before, a skill tree asked four steps (format, cut, look, visuals) and showed skill names.
- Mix and match: keep a style and take any one part (cut, captions, title, layout, visuals or sound) from another style. Save the mix under a name and it becomes a new style card in your library (`custom/recipes/`).
- Each style is a recipe: one folder per kind of video with its parts, up to 20 rules for that kind only, and the render checks it must pass. Your skill tree's formats load as recipes.
- When the footage and your words make the kind of video clear (a tall talking take, say), Claude picks the style and asks nothing. Otherwise it asks once, with at most 3 styles.
- The review page says which style the edit used. Swap the style there and Claude remakes the edit with the new one.
- Rules can belong to one kind of video (`taste.py add --recipe reel`). An edit only gets the every-video rules and its own recipe's rules. `taste.py types` proposes a kind for each every-video rule as a sheet to review; `--apply` moves them after you check it.
- Reference reels live in one library (`custom/references/`), each linked to the recipes it shows. At the stills, Claude puts the draft's stills over the reference's to compare.

## ai-editor 2.7.63, creator-teardown 2.7.63 (2026-11-28)
- The Trial reels tab works on every edit. Before, it showed on edits with no trial reels plan but jumped straight back to Notes when clicked. Now it lists the trial reels you've made (Open), and + New trial reel makes one from this edit with all your edits kept. When Claude plans trial reels, the tab shows that plan as before.

## ai-editor 2.7.62, creator-teardown 2.7.62 (2026-11-27)
- Approve the cut opens a panel to start the edit: the style for the edit, and a box for anything Claude should know for it ("no zooms in the first 5 seconds"). Start the edit approves the cut and hands Claude both. Before, the button read "Approve the cut and add captions" and the panel had only the style.
- Words or pieces you cut on the page now only skip on the draft you cut them on. A new draft no longer jumps over the same seconds of a different video, so it starts where it should.
- The home page's style picker goes in four steps, from the library's skill tree.

## ai-editor 2.7.61, creator-teardown 2.7.61 (2026-11-26)
- Two videos started at once each get their own Claude again. With a Claude Code that doesn't report a session id, every Claude looked free, so the first one took both videos and the window opened for the second found nothing to do. Now such a Claude is told apart by its own process.

## ai-editor 2.7.60, creator-teardown 2.7.60 (2026-11-25)
- Duplicating a timeline and starting a trial reel take one click. The version tabs above the timeline now show on every video, with + Duplicate (a copy with your edits) and + Trial reel at their right end.
- + Trial reel makes a copy named Trial 1, Trial 2 and so on, after the trial reels divider, and opens it. A note for Claude is written and waiting ("a new opening line, a new look and a new CTA"): send it, change it, or recut the copy by hand.

## ai-editor 2.7.59, creator-teardown 2.7.59 (2026-11-25)
- Answer Claude's multiple-choice questions in the editor window or in the Claude chat, whichever you reach first. While the question is up in the window, type your answer in the chat: a word, your own answer, or the option's number ("2", or "1, 3" when it takes several). The window's card then says "Answered in the Claude chat." and closes. Before, the chat only showed "Asking in the editor window" and you had to answer there, or press "Answer in Claude Code instead" first.

## ai-editor 2.7.58, creator-teardown 2.7.58 (2026-11-24)
- Playback stops lagging once the light copy of your footage is ready. A new video plays its original file (a 4K take is heavy) for the minute or two that copy takes to make. Before, the page kept playing the original until you reloaded it, so a 4K take lagged the whole session. Now it switches to the light copy by itself.
- Download gives you the timeline as the page shows it, with every image, video, text and sound you added. Before, it handed over Claude's last draft, which has none of your own additions. When the last export is older than your changes, Download makes a new one first and downloads it when it is done.
- The Export box says when your newest changes are not in the last export, with Export again, instead of offering that older file.
- The keyboard shortcuts Q and W are called Cut left and Cut right (in the help panel, the shortcut editor and the timeline buttons' tips).

## ai-editor 2.7.57, creator-teardown 2.7.57 (2026-11-23)
- Approve on the cut asks which style to make the edit in. Every style on your home page is in the list, with this video's style picked. Before, Approve made the edit in the default style with no choice.

## ai-editor 2.7.56, creator-teardown 2.7.56 (2026-11-19)
- Pick a text and click a look in the Text panel: the text changes to that look, keeping its words, size, place and time. Before, the click added a second text at the playhead. One undo puts the old look back. With nothing picked, a click still adds a new text, and Add text always does.
- Pick a picture of words (a title or caption line made as an image) and click a look: it becomes a real text in that look, in the same place and time, so you can retype and restyle it.
- The Text panel says what a click will do, and marks the picked text's look.

## ai-editor 2.7.55, creator-teardown 2.7.55 (2026-11-19)
- Every version of a video has its own tab above the timeline: main, then each trial reel (t1, t2, ...). Click a tab (or use the left and right arrow keys on the tabs) to see that version's video and its own timeline. Edits stay on that version. Before, one Version menu in the player bar swapped them.
- A new draft no longer shows two identical Video tracks. When the timeline already played the new draft's video as the draft came in, it was kept as if you had added it by hand, on a second Video track.

## ai-editor 2.7.54, creator-teardown 2.7.54 (2026-11-18)
- The timeline stays where you scroll it. Before, with more rows than fit (an audio track added, say), every redraw (sound waves arriving, playback, picking or changing something) jumped the rows back to the top.

## ai-editor 2.7.53, creator-teardown 2.7.53 (2026-11-17)
- Sound plays in sync with the picture on the edit page again. Since 2.7.45 every clip's sound went through the browser's Web Audio engine (for the volume boost), which in Chrome plays late by the speakers' delay, most with Bluetooth headphones. Now only a clip you boosted above 100% goes that way.

## ai-editor 2.7.52, creator-teardown 2.7.52 (2026-11-13)
- A new video no longer lands on a Claude that is still working on another one. Before, a Claude in the middle of a render or a long round looked free after 15 minutes, so it took the next new video too and both projects clogged one session. Now anything written in an edit in the last hour counts as busy, and the new video gets a Claude of its own.

## ai-editor 2.7.51, creator-teardown 2.7.51 (2026-11-13)
- A video clip's sound wave fills the clip, centred, until its frames are ready (or when there are none). Before, it sat in a thin strip at the bottom under an empty band.
- Sound waves draw on a loudness scale like CapCut's, so speech fills the clip instead of a thin line.
- Delete to the playhead and Delete from the playhead (Q and W) follow your keyboard shortcuts; change them under Keyboard shortcuts.
- Frames on the timeline come in about 4 times faster on long videos (a 10-minute draft: 11 s instead of 48).

## ai-editor 2.7.50, creator-teardown 2.7.50 (2026-11-13)
- Claude keeps your edits. When a new draft comes in, the timeline is built again from it, so everything in the draft is on the timeline, and every change you made on the last one (a move, a resize, a trim, a delete, something you added) is put back on top. Claude's change wins only on something it was asked to change. Claude is also told never to delete or rebuild the timeline.
- Before, a new rendered draft could leave the timeline on the old draft's video, so the new draft's texts, cards and sounds were missing from it.
- Sound effects that came from a full file path, and the red X stamp, are now items on the timeline. They used to be left out.
- Duplicate this timeline (in the ⋯ menu) copies the timeline on screen, with all your edits, into a new version and opens it. Changing the copy leaves the original as it was.
- Changing the speed of a clip keeps its footage: 2x makes it half as long. On the main video, everything after it moves up and the captions are retimed to match.

## ai-editor 2.7.49, creator-teardown 2.7.49 (2026-11-13)
- The timeline works like CapCut's. It runs the whole width of the window under the panels, the video and the notes, and a bar above it drags to make it taller or shorter.
- One toolbar on top of the timeline: undo, redo, split, delete to the playhead (Q), delete from the playhead (W), delete, add Text, add Audio, add a Track, and the zoom on the right.
- Clips show what is in them. A video shows its frames over its sound wave (a silent clip is frames only), a picture shows itself, and the rows for footage, pictures and sound are taller than text rows. Track rows start with an icon for their kind.
- Clips are solid blocks in one colour per kind. The picked clip gets white grips on both ends to drag, and hovering a clip shows its grips.
- Properties has its own column beside Media, Text, Captions or Sounds, so picking something never swaps out the panel you were using. Media, Text, Captions and Sounds always open when clicked (× closes them). Properties opens and closes from its rail button or its ×.
- The video no longer jumps up while you work.

## ai-editor 2.7.48, creator-teardown 2.7.48 (2026-11-12)
- Click a keyframe diamond on a clip and the playhead jumps to it, with that keyframe open in Properties. Before, only the diamonds in the rows under the clip did this.
- Zoomed-in footage shows all its handles. A box bigger than the frame draws past it, over the stage, and its corner and rotate handles move in to the edge you can see, so you can always drag to resize or rotate.
- Every number in Properties (scale, position, rotation, opacity, size) changes when you drag across it, left or right, like CapCut. Shift for bigger steps. A click without a drag still types in it.

## ai-editor 2.7.47, creator-teardown 2.7.47 (2026-11-11)
- Text is added the CapCut way. The Text button opens a Text panel: a big Add text button, then every look as a large tile drawn in its look (plain, white box, black box, pill, bold outline, soft shadow, highlight, white card, a Comment "WORD" box, a name label, a big title). Click a tile to add it at the playhead, or drag it onto the video or onto the timeline to put it there.
- A new text starts with the caret in it, ready to type. Double-click any text on the video to type in it: Enter is a new line, Esc or a click away finishes.
- Properties has a Style section like CapCut's: text colour, then Stroke, Background and Shadow, each with a switch, colour swatches and sliders (stroke width; background opacity, roundness and padding; shadow opacity, blur, distance and angle). The video changes while you drag, and letting go is one undo. A look tile sets these rows, and changing a row afterwards keeps the rest. Text shadows now show in the player and the export.
- New things never land on another kind of track or on top of a clip. A text goes on a free text track, a picture or video on a free picture track, a sound on a free sound track, or a new track of that kind just above the others. Dropping onto a row puts it there only when that spot is free.
- Copy and paste anything on the scene: Cmd+C copies the picked items (several at once, keeping their timing and rows), Cmd+V pastes them at the playhead, Cmd+D duplicates right after, Cmd+X cuts. Right-click a clip for Copy, Paste, Duplicate and Delete. Pasting into another video copies the files it needs into that video. A screenshot on the clipboard pastes as a picture.

## ai-editor 2.7.46, creator-teardown 2.7.46 (2026-11-10)
- Text with a box over two or more lines looks like Instagram's text box: one rounded box per line, every line centred with the same padding, the lines touching cleanly with smooth inside corners. No line cuts into the one above any more.
- Properties works like CapCut's panel: tabs per kind (Text | Animation, Video | Audio | Animation | Speed, Audio | Speed), text looks as picture tiles (plain, outline, white box, black box, block, shadow), fonts shown in their own font, colour swatches, animations as tiles that play on hover with one duration slider, sliders with the number beside them for size, scale, opacity, rotation, volume and speed (plus 0.5x to 2x buttons). Width, height and the extra look settings sit under Advanced; timing sits at the bottom, folded.
- Sound rows are taller with a white volume line always showing: drag the line, or drag the waveform up or down, to turn a clip up or down, with the dB showing. Drag sideways first to move it.

## ai-editor 2.7.45, creator-teardown 2.7.45 (2026-11-09)
- Turn a clip's sound up or down on the timeline. Every clip with sound has a volume line across it: drag it up or down and you hear the change as you drag. A label shows the level in dB, and it snaps back to 0 dB, the sound as it was.
- Boost up to +12 dB, in the player and in the export. Down to silence at the bottom.
- Video clips show their waveform too, and it grows and shrinks with the volume.
- With several clips picked, dragging one line moves them all by the same dB.
- Properties shows the volume in dB with the same range.

## ai-editor 2.7.44, creator-teardown 2.7.44 (2026-11-09)
- Notes reach the Claude that last worked on the video, in the Claude desktop app too. A desktop session listens in the background and wakes up the moment you press Submit feedback to Claude.
- The top bar says where your notes go: your desktop session, your Terminal Claude, or a new Claude, with the session's short id and whether it is listening, working or not listening.
- A desktop session that isn't listening never gets a Terminal Claude opened in its place. The top bar says so, with Open the desktop app; Start a new Claude is in the ⋯ menu.
- Only one Claude listens on a video. A newer one takes over and the older one stops.

## ai-editor 2.7.43, creator-teardown 2.7.43 (2026-11-06)
- Add audio in the editor. The Sounds panel lists your sounds, the ones you picked for a moment first. Play one to hear it, search, then Add puts it at the playhead or drag it onto the timeline. It goes on the first audio track free there, or a new one.
- Your own files. + Audio opens a file picker for mp3, wav, m4a, aac, flac, ogg, opus, or a video whose sound you want. Dropping an audio file from Finder on the timeline adds it where you drop it; on the video, at the playhead. A long song stops at the end of the video.
- Every sound is copied into the edit, so the export has it on any Mac.
- Audio clips show their waveform. Move, trim either edge, Alt-drag to slip, split and delete them like any clip. Drag a top corner to fade in or out. Volume and fades are in Properties, and each track mutes.
- What you add is heard at once in the player and in the export.

## ai-editor 2.7.42, creator-teardown 2.7.42 (2026-11-06)
- Split and delete work everywhere. S or Cmd+B splits the picked clip at the playhead, or with nothing picked the video under it. Delete or Backspace takes out the picked clip, or the one under the mouse once you move onto it, and the gap closes. Split and Delete buttons sit beside the timeline zoom. Each is one undo.
- Keys no longer stop after you type in Properties. Clicking a clip or the video lets go of the field, so the next pick shows its own settings and S and Delete work.
- A split keeps the zoom. Both parts hold the picture exactly where it was.
- Keyframes you can see. A picked clip opens a lane under its track with a row per animated setting and a diamond per keyframe, the AI's zooms included. Click a diamond to go there and see it in Properties, drag it to move it, press Delete to remove it, and pick its ease (linear, ease in, ease out, ease in and out, hold). Properties opens if it was closed. The diamond beside a field adds a keyframe; a keyed field shows in yellow. Scale is now a field.
- The AI's cuts are easy to find. A yellow tick per cut on the ruler at any zoom, with what was taken out and Bring back on hover. The Video row's list button shows every cut with its time, reason and words. Up and Down jump between cuts.
- No black strip down the side. Footage the house centre step slid over is zoomed just enough to fill the frame, and scenes already made heal the first time they open. New scenes zoom about each zoom's own point, as the render does.

## ai-editor 2.7.41, creator-teardown 2.7.41 (2026-11-06)
- The Properties panel closes. Its × hides it and the video gets the room; picking something keeps it closed, so the video never jumps. Properties in the left rail opens it again, and so does any tool there. It remembers which way you left it.

## ai-editor 2.7.40, creator-teardown 2.7.40 (2026-11-05)
- Scenes. A cooked. edit now opens as a scene: the footage, every text, picture, card, caption and sound is its own item on its own track, drawn the same way on the page and in the export.
- Every element movable. Press on anything on the video to move it, drag a handle to resize or rotate it, crop a picture or a clip, and trim or slide it on the timeline. Its settings open on the left.
- AI cuts as clips you can drag back. Each piece the AI kept is a clip of your raw take. A thin yellow line marks each cut: hover it to see what was taken out and why, and press Bring back, or drag a clip's edge out to get the words back. Everything after it moves with it.
- Export from scenes. Export renders the scene exactly as you see it, with Show in Finder and Download.
- Trial reels and other versions get the full timeline. Each version is its own scene: move, trim and export it like the main draft, with its own undo. The export carries the version's name.
- Resize like Canva. The handles sit on the element as you see it, even while the footage is zoomed. A corner keeps the opposite corner still (Alt resizes from the centre) and keeps a picture's, clip's or card's shape (Shift frees it). A text's corner scales its words and box; its side changes the wrap. Edges snap to the centre and other items while you resize.
- Nothing stops at the reels safe zone any more. Moves and resizes go anywhere on the frame.
- A click on empty space picks nothing: the black around the video, an empty timeline row, or the footage while something else is picked. Picking no longer highlights a text's words.
- One editor for every video. Every draft opens in the scene editor by itself, a cooked. edit or a finished MP4 from another skill, and everything in it moves. A finished MP4 is one clip you can move, trim and crop, with the texts, sounds and cuts you already made on it kept as their own items.
- Claude's work arrives as elements. When you send notes on a draft, Claude answers them on the scene: a screenshot is a picture, an animation is a clip with a see-through background, a text is a text, a sound is a sound. Each one shows up on the page within a few seconds, with no new render, and you can drag, resize, trim or delete it like anything else.
- See what Claude changed. Its items carry a small Claude mark on the timeline until you touch them. The notes panel lists Claude's changes, each with Undo and Redo, and Cmd+Z takes a whole Claude change off in one step while your own edits since stay.
- Claude edits trial reels too. A note on a version is answered on that version's own scene, with its own list of Claude's changes and its own undo.

## ai-editor 2.7.39, creator-teardown 2.7.39 (2026-11-05)
- Export. Edit, then press Export: it renders exactly what the page shows and saves the video, with Show in Finder and Download. No feedback to Claude, no approve, and it works while Claude is busy (it exports what you see now). Exports also go to your library's exports folder, and home shows when a video was exported.
- Drag on the video like Canva. Press on a text or a picture and drag it straight away; a click picks it, a double-click types. Texts win over the picture under them; Cmd-click reaches the picture. Bigger handles with their own cursors, corners that never hide under another item, and the video no longer jumps while you drag.
- A text that is already in the video picture shows as "In the video" instead of a second copy you could drag. Sounds already mixed in are not played twice.

## ai-editor 2.7.38, creator-teardown 2.7.38 (2026-11-05)
- Ripple. A magnet on the Video lane (on by default) takes a cut piece out of the timeline and pulls everything after it left, as the video will play. A join mark sits where pieces meet: double-click it or press Delete on it to bring the piece back. Cuts now come out of cooked.'s own drafts too, by themselves.
- One undo for everything. Every hand edit undoes and redoes, deleting a picture too, and the button says what it will undo.
- Editor keys: Space, J/K/L, a frame or a second at a time, jump between edges, copy, paste and duplicate at the playhead, pick the whole lane, Q and W trim to the playhead.
- Your own shortcuts. Press ? to see every key and change any of them: click a key, press the new one. It warns when a key is taken and offers to swap. CapCut and Premiere Pro / Resolve presets, Reset and Reset all, and the same editor in home Settings. Saved once for every video.
- Properties. Pick anything and its settings open on the left: text position, rotation, opacity, alignment, animation and text colour; picture position, scale, rotation and opacity; sound volume, fades, trim and mute. Several picked show what they share.
- Handles on the video. A picked text or picture moves, resizes and rotates right on the video, snapping to the centre, other items and the reels safe zone. Alt-drag copies it, arrows nudge it.
- Brand kit. A Brand page on home: import your BRAND.md, edit it there, or let Claude make one from your website. Every edit uses your colours, fonts, logo and voice.

## ai-editor 2.7.37, creator-teardown 2.7.37 (2026-11-05)
- Every draft edits live, not only cooked.'s own plan renders. A finished video from any skill plays in the live player with your texts, sounds and lanes on top, so a change shows at once.
- Hand edits on those drafts go into the video by themselves: texts, sounds and video cuts render onto the draft in the background, the cut pieces come out, and nothing becomes a note for Claude. The draft Claude made stays as the base, so nothing is drawn twice.
- A cut piece plays without it straight away, and its toast says so.
- Teach your styles and skills from any note, any round. "Make this a rule" on a note saves it straight to this video's style, My style, another style or one of your skills (trial reels, talking head and the rest), with Undo.
- New style from this video sits in the video page's menu at any time, and home's New style can start from a video.
- After the final approve, the rules card opens over the video. A "Rules to review" button reopens it, and home lists every video with rules waiting.
- If no Claude is running for the video, cooked. reads your notes itself in the background, so the card never sits on "Claude is reading your notes".

## ai-editor 2.7.36, creator-teardown 2.7.36 (2026-11-03)
- The timeline has lanes. Images, Text and Sounds each get a lane per overlap, so nothing sits on top of anything else. Drag an item up or down to move it to another lane, or below the last one to make a new lane. A later lane draws on top in the video.
- Each lane has hide (mute for sounds) and lock. A hidden lane leaves the video and comes back when you show it. A locked lane cannot be picked or moved.
- Moves and trims snap to the playhead, to every other item's edges and to caption words, with a yellow line and the time. Hold Cmd to drag freely.
- Shift-click picks several texts, images or sounds. Drag one to move them all, or press Delete to remove them all. Each is one undo.
- The Support cooked. link lets you choose how much to give.

## ai-editor 2.7.35, creator-teardown 2.7.35 (2026-11-03)
- Support cooked. cooked. stays free, and a Stripe link (pay what you want) now sits in the sidebar and in Settings. After you have finished 2 videos, one popup asks once: Not now asks again in 30 days, Don't ask again never does. The repo has a Sponsor button too.

## ai-editor 2.7.34, creator-teardown 2.7.34 (2026-11-03)
- Songs on the timeline edit like CapCut. Drag either edge to trim (the handles show on hover), drag the middle to move, and Alt-drag to slide which part of the song plays. Press Cmd+B or Split in its box to split it at the playhead, then Delete cuts a piece away. Every step undoes, volume too, and it goes into the video by itself.
- A song baked into the draft keeps its name and its handles.
- Text on the video clicks and drags again in live mode: its click target had been hidden, so a click picked the picture under it. A text with the cursor in it drags when you press and move, and a plain click still places the cursor. A picked text sits over pictures.

## ai-editor 2.7.33, creator-teardown 2.7.33 (2026-11-02)
- Hand edits just update. Caption style, caption words and timing, and sounds on the timeline go into the video by themselves, with no note in the chat. A note is only written when the draft cannot be updated by itself, such as while Claude has it or when its render is gone.
- A caption style reaches every frame, so it takes a full render in the background. The live player shows it at once, and Approve waits until the video has it.
- Cmd+Z and Shift+Cmd+Z work on caption size, place, colour, look and words, on text (moved, resized, restyled, added, deleted) and on sounds added or removed. They work right after using a slider too. Undo and redo buttons sit in the control row.
- A text saves itself when you let go or stop typing. A click anywhere else lets it go without losing the change.

## ai-editor 2.7.32, creator-teardown 2.7.32 (2026-11-02)
- The back button and the logo always take you home from a video page. If the editor's window stopped, for example when the Mac restarted, they start it first.

## ai-editor 2.7.31, creator-teardown 2.7.31 (2026-10-30)
- The chat icon sits at the far right of the top bar and stays there: it opens and closes the panel.
- The timeline stays on an approved draft and on trial reels, to look and scrub. A trial reel shows its ruler, playhead and video bar.
- The version list is the app's own menu, with bigger rows that are easier to click.
- A trial reel no longer jumps at the main draft's cuts, and its transcript no longer offers to cut words.

## ai-editor 2.7.30, creator-teardown 2.7.30 (2026-10-30)
- The playhead drags again on the edit page: from its handle, the ruler or any empty part of a row. The video follows.
- A zoomed-in timeline scrolls and follows the playhead again.
- The Captions row shows the words at any zoom, and the Video row no longer repeats them.
- An AI chat icon in the top bar opens the panel when it is closed.

## ai-editor 2.7.29, creator-teardown 2.7.29 (2026-10-30)
- New versions install themselves while the window or a video page is open and nothing is being made. Open pages refresh on their own and say what's new. Turn it off in Settings, under Updates.
- On a trial reel (picked in the Version menu), the notes box works after the video is approved: "Note on t2 at this moment..." goes to that trial, and Claude answers on the Trial reels tab.
- A new version shows Update on the edit page too, and a page never refreshes itself while you type on the video.
- The edit page is tidied the way CapCut lays it out. The rail shows only the edit tools, with Transcript first (the logo goes home). The transcript is a panel on the left and the video sits big in the middle. One row holds play, time, speed, Watch/Compare, sound, safe zone, full screen and zoom. One timeline: the extra scrubber and its bar row are gone, and each row is named Video, Images, Text, Captions or Sounds with its one action as a small icon. Captions are calm grey until you pick one. The "This is the edit" line is gone. After you approve, the top button says Approved instead of offering Approve beside Undo approve.
- Claude's timeline notes keep one line per thing: moving a sound again replaces its line, and a sound added then removed leaves nothing, so the note no longer grows with every change.
- The notes panel closes: × beside its tabs hides it and the video gets the room, Notes in the top bar brings it back, and the page remembers. Writing a note opens it again.
- Timeline keys, CapCut's: click any clip (text, caption, image, sound, video piece) to pick it, then Delete or Backspace takes it out. Cmd+B or S splits at the playhead, Cmd+D copies the picked text right after it, Alt+Left and Alt+Right nudge the picked clip 0.1 s (1 s with Shift), Esc lets go. Keys always go to what you clicked last, so words picked in the transcript earlier never take a Delete meant for a clip. Point at a clip without clicking and Delete takes that one out instead.
- The editor learns from what you do, not only what you type: at the approve, your moves, resizes, fonts, caption changes, cuts and sound levels become proposed rules, and a kept one with a setting changes the next draft. Each draft lists the rules it used, and Turn off stops one without deleting it.
- The edit plays live on its review page: the video you watch is the edit itself, drawn from its plan, so typing a caption or a text, a colour, a moved or dropped picture, a sound or a cut shows in the real frame at once. No blurred box, no Preview label, no second copy. The MP4 still plays for the cut, older drafts, other versions, compare and a render finished by hand.
- Drag a caption's edges on the Captions row to show it longer or shorter, or drag it to move it; an edge pushes the next caption along. The video shows it at its new time straight away and it bakes into the video by itself.
- A picked image lets go when the video plays past it or you click anywhere else, and an open text saves and closes the same way. No Done needed.
- A Media tool on the edit: upload or drop images and videos, then drag one onto the video (or the timeline) and it is on screen there at once, from the playhead, 3 s for a picture or the clip's length up to 10 s. Move, resize, retime and delete it like any card; it goes into the video by itself, no Claude needed.
- On the edit, select words in the transcript and press Delete to cut them: they strike through, the Video row and playback skip them at once, and Claude gets the words in one note. Delete on struck words puts them back, Cmd+Z undoes. The transcript also folds to its header with the arrow in its corner, kept in this browser.
- Click a caption and the Captions panel opens on that line: its words, then Look, Size, Position, Colour, Highlight and Words at a time. Each change shows on the video at once as a preview, and you can drag the caption up or down. Saved for this video only; the next draft has it.
- Timeline, CapCut style: drag a split line to move it (a cut gets longer or shorter with it, snapping to word starts), double-click one to remove it, and a new Images row shows every picture on screen: click it to select it on the video, drag it or its edges to change when it shows, and it goes into the video by itself. Cmd+Z and Shift+Cmd+Z undo and redo timeline edits.
- Text is edited on the video, like CapCut: click a text to type straight into it, drag it to move it, drag any corner to size it, and drag a side to bring its width in (it wraps sooner). Enter saves, Esc cancels. The panel shows the same text, size and width.
- Text takes a font (10 Google fonts, TikTok Sans by default) and a colour: 24 colours, a colour wheel for any colour, or a hex code. On a box the colour is the box, and its words turn black or white to read.
- Block: a new look with one box that hugs the whole text. Box keeps a box on each line.
- Texts already in the video can be clicked on the video to change them. Font, colour, width and Block stay when Claude plans the video again.
- Drag a text on the timeline's Text row to move it in time, or drag either edge to make it start or end somewhere else.
- A Video row on the timeline: Split (or S) splits the video at the playhead, click a piece and press Delete to cut it, Delete again puts it back. The page plays without the cut pieces straight away; Submit feedback and Claude cuts those words from the next draft.
- Drop an audio file (a song, a voice-over, a sound; up to 200 MB) on the timeline, or Choose an audio file under + Sound. It plays with the video at once. Drag it along the Sounds row, drag its edges to trim it, click it for its volume, Play and Remove, or press Delete. Sounds from your library drag along the row too.
- Drop a video or an image on the timeline (at that spot) or on the video (at the playhead). It goes in Anything to add? with the words said there, and Claude puts it on screen on them.

## ai-editor 2.7.28, creator-teardown 2.7.28 (2026-10-24)
- One Claude control on the video page: a dot and what Claude is doing (working on your notes, waiting for your notes, open, or not running), with one button. Show Claude brings its Terminal window to the front; Start Claude carries on in the Claude that worked on the video. Copy for Claude, Copy session and Open a new Claude are gone.
- A Claude page in the editor window lists every video's Claude with Show, Stop and Start, and the sidebar says how many are running. Stop closes that Claude; the video, notes and drafts stay.
- Feedback on trial reels once they are made: a box under them on the Trial reels tab, for the trial on screen (at the moment you are on) or all of them. Claude changes those trials, puts each back in the Version menu, and answers under your note.

## ai-editor 2.7.27, creator-teardown 2.7.27 (2026-10-24)
- Teach your style from this video says where the rules go: a Save to list with this video's style first, your other styles, and New style from this video (a named copy of the style with these rules).
- YouTube (16:9) cuts breathe: pauses up to 0.30 s instead of a reel's 0.15 s, and Claude keeps each joke's beat as you said it (before a punchline, after a joke, before a reaction), up to 1.2 s.
- Trial reels: a trial-reels skill makes versions of an approved reel that each look like a different video (the type first: story, list or pitch), puts them on the Trial reels tab, and posts only the ones you pick, spread over the day. Posting can graduate a Trial Reel automatically or only when you say.
- Two caption edits made right after each other no longer drop the first one from the note.

## ai-editor 2.7.26, creator-teardown 2.7.26 (2026-10-23)
- New video: "Add images or links" is now "Add videos, images or links". Choose, drop or paste videos (up to 2 GB each) as well as pictures and links, up to 50 in all. Each file uploads on its own with a progress bar; a video shows a frame from it. Claude puts each one in first, on its "Show when I say..." words.
- B-roll has Specific clips: drag clips in, choose files, or Pick from folders to tick clips inside a connected folder. Every specific clip goes in the video; the ticked folders fill the rest.
- The video page's "Anything to add?" takes videos too, uploaded one at a time with progress.
- The timeline zooms and pans like CapCut: Cmd + scroll or pinch zooms where the pointer is, a sideways swipe or Shift + scroll moves along, and -, a slider, + and Fit sit above it (Cmd = and Cmd - zoom, Shift Z fits). While playing it follows the playhead. Text, Captions and Sounds rows zoom with it.
- Full screen has controls: a scrub bar that shows the time where you point, play, -5s and +5s, the time, and Exit full screen. They hide while playing and come back when you move the mouse.

## ai-editor 2.7.25, creator-teardown 2.7.25 (2026-10-21)
- Text and Sounds rows under the timeline on the edit, like CapCut's: each clip is as long as it lasts, a sound shows its waveform, with a ruler, a playhead and - / + zoom (it opens at about 15 s a screen). A Captions row shows every caption line; click one on the timeline or on the video to retype it in the Captions panel's Lines (Enter saves and goes to the next line), x takes a line out. + Text and + Sound add one at the playhead (+ Sound picks from your sound library, each with Play). Click a text to change it, click a sound to hear it in place, and x on any of them takes it out.

## ai-editor 2.7.24, creator-teardown 2.7.24 (2026-10-21)
- A Sounds tool beside Text and Captions: the sound library. Each moment that gets a sound (a card slides in, a logo pops, a zoom, a big moment, an impact, a card leaves) has Play, Default, Off and your own sound files (+ Your own). Picks are for every video.
- Click a card (a picture, a page, a logo) on the edit to move it, resize it from a corner, or delete it. Reels keep it inside the safe zone.
- A Captions tool beside Text: how many words show at a time (1, 3, 5 or a sentence) and the caption look, for this video.
- Text has its own panel on the left, like Tella: the Text tool in the menu opens it, Notes stay on the right. Pick a look (Plain, Outline, Box), type, drag it on the video. Click any text, in the list or on the video, to change its words, look, place or time (Start here, End here), or Delete it. Sent texts change too.
- The left menu has Check for updates, always, on the video page and the home window. It turns into Update to <version> when one is out, and says when you are up to date.

## ai-editor 2.7.23, creator-teardown 2.7.23 (2026-10-21)
- Sending notes with no Claude listening goes to the Claude that worked on the video first: still open in Terminal, the notes are typed into it; closed, its conversation opens again. A new Claude only when there is neither.
- The Claude card on the video page has Copy session: the command that opens that Claude's conversation in a terminal.

## ai-editor 2.7.22, creator-teardown 2.7.22 (2026-10-20)
- Check now sees a new release the moment it is out. It read GitHub's 5-minute cached copy before, so a fresh release could still show as the old one.

## ai-editor 2.7.21, creator-teardown 2.7.21 (2026-10-20)
- Check now asks GitHub on every press. A press while a check is running waits for that check.

## ai-editor 2.7.20, creator-teardown 2.7.20 (2026-10-20)
- The sidebar's Making card has Stop for a video Claude is fixing from its review page, the same Stop as on that page.
- Settings' Check now asks GitHub on every press (10 s apart), skips GitHub's 5-minute cached copy, waits for the answer and says when it last checked.
- New video has a B-roll section (tick your Drive folders, or leave Claude decides on) and an Additional instructions for Claude box. Copy a reel takes a reel link and remakes it with your b-roll, the reel's words on screen and its sound, then opens it in the editor.
- Settings has an Auto-post your videos card: paste a Zernio key, connect any number of Instagram, TikTok, YouTube and other accounts, and Claude posts an approved video now or at a set time. A video's ⋯ menu has Rename.
- Questions from a Claude that is not working on a video (another project, research, setup in another folder) stay in its own terminal. They no longer pop up on Home or a video's page.
- Sending notes or approving with no Claude on that video opens a new Claude in its own Terminal window that carries on with the edit. A video whose Claude stopped mid-round shows "Stopped? Open a new Claude".
- Copy for Claude on the video page: when the Claude that made a video is closed or stopped answering, one button copies what a new Claude Code session needs to pick the edit up and apply your notes. The page no longer says Claude is working when it has stopped.
- Dragging a video or a style into a folder moves it: Your videos and Styles show only what is in no folder, and their counts match.
- Add text on the edit: T in the note box, type, drag it on the video, pick Plain (white), Outline (white with a black edge) or Box (black on white). It renders as typed on the next draft, for 3 s or over an i/o range.
- The video page's left menu always shows. With the window closed, a click opens it.
- A video's versions are one Version dropdown beside Watch and Compare, so long names no longer squeeze the player bar.
- A finished reel gets a Trial reels tab: Claude's spare hooks and versions, a type menu per version (pick several, or let Claude decide), Add a version, Ask Claude, and Make. Trial reels list under their own heading in the Version dropdown.

## ai-editor 2.7.19, creator-teardown 2.7.19 (2026-10-15)
- The video page's left rail has Skills, and the Skills page loads when opened from a link.

## ai-editor 2.7.18, creator-teardown 2.7.18 (2026-10-15)
- The sample styles lean on animations. Card edit: fewer cards (20 a minute, was 30), three in four of them
  animations, no list cards of words. 50/50: animations 85 in 100, no list cards. Motion design: Lots of animations,
  the app in use on, more animations than logo tiles.
- Notes on a sample style's video teach that sample style (they always saved there); the page now says "Teach Card
  edit from this video" instead of "Save what you liked as your own style".

## ai-editor 2.7.17, creator-teardown 2.7.17 (2026-10-15)
- The transcript lights the word you hear, not the word the video has reached: it allows for your speakers' or
  headphones' delay, times the playback speed, so it stays in step at 2x and on Bluetooth headphones.

## ai-editor 2.7.16, creator-teardown 2.7.16 (2026-10-15)

- After an update, every open page moves onto the new version by itself: the window and each video's page restart on
  it within about 15 seconds, so a video page never keeps showing the old version.
- The video page's left rail has an Update button when a new version is out. It runs the same update as Settings.

## ai-editor 2.7.15, creator-teardown 2.7.15 (2026-10-15)

- An Update button in the sidebar when a new version is out. One press installs it and the card shows the steps.
- A question from Claude that no page could show (or one it typed in the Terminal) now puts "Claude needs you in the
  Terminal window" with the question on every open page, with a chime.

## ai-editor 2.7.14, creator-teardown 2.7.14 (2026-10-15)

- Approving the cut goes straight to the full edit. The frames preview, and its second approve, are gone; Claude
  still checks the frames itself before rendering.
- The note box keeps its shape while you type: the time and your words on top, the version, attach and send buttons
  always in the same place underneath.

- The New style tile at the end of Styles opens the same New style window as the button, instead of making a blank
  style straight away.
- An analysing card has a Stop button, and the first-run "Analysing your format" page has Stop analysing. Stop ends
  that creator's analysis only; others keep going.
- Analyse a format has "What do you like about them?": write what you like (the captions, the zooms, the sound) and
  Claude looks closer at those parts. Add files too, by Add files or by dropping them on the box: example videos,
  screenshots, PDFs or notes. They are copied to your library's references folder and handed to the analysis.
- A new video opens its Claude with the editor loaded when the editor was installed for one folder only (a cloned
  repo). Before, the new Terminal said it could not find /ai-editor:start.
- Every style page starts with a chat box. Type what to change (Enter sends, Shift+Enter is a new line) and a Claude
  opens in a new Terminal window and changes the style. A skill style's words go into its skill. Your words and
  Claude's reply show above the box.
- Make a new skill is a chat box too: say what you like (the look, the pace, creators to copy) and a Claude opens to
  build it with you.
- A skill style's page is shorter: the skills it calls are one line under What runs.
- The Skills page scrolls.
- Each style's What runs can take other skills: Add a skill, before the edit (on the cut) or after the video (on
  the finished video, like a thumbnail or a description). Or tell Claude in the style's chat. New video shows what
  will run for the picked style.
- The video's notes panel lists its skills: the ones it ran, the one running now and the ones still to come.
- The sidebar's Making card has Stop. Claude stops at its next step, even mid-run.
- When Claude waits for you in the Terminal (a permission prompt, a question), every open page says so and chimes once.
- Pressing Make my video again on the same clip while it waits for its Claude opens no second job or Terminal window.
- The notes panel says Submit feedback to Claude, and notes not sent yet say so.
- After Accept all suggestions, Undo brings them back, and Show suggestions again lists every kept one so you can
  bring any back.
- Settings, Update works however the editor was installed. A cloned repo on main with no changes of its own gets
  git pull; a marketplace added from a cloned folder is pulled first; only a fork is sent to Claude to update.
- An approve can be taken back. While Claude works on it the button says Stop and undo approve; after the final
  approve it says Undo approve. Either opens the draft for notes again.
- Approve sits in the top right of the video page, not under the notes.
- A new draft opens where you were in the video, not at the start.
- On the video page, drag the line between the video and the transcript, or the edge of the notes panel, to resize
  them. Double-click a line to put it back.

## ai-editor 2.7.13, creator-teardown 2.7.13 (2026-10-14)

- The window tells you when Claude needs you. A new question plays a soft chime once (not again on reload) and
  the tab title says so. A draft that finishes chimes too. While the tab is hidden, both show a system notice once you
  press Turn on alerts in Settings. Settings has Sound when Claude asks or finishes (on by default, this browser only).
- While a Claude is working, the sidebar card says which video and the step (Claude is working on my-video:
  Cutting the mistakes), and the tab title shows it (Making 1 · cooked.).

## ai-editor 2.7.12, creator-teardown 2.7.12 (2026-10-14)

- The block on a Claude editing the editor's own files is gone. A Claude making a video can change the editor
  again when a style needs it, such as see-through animations.

## ai-editor 2.7.11, creator-teardown 2.7.11 (2026-10-14)

- Card edit never shows a card of words alone. A notes card now looks like real notes: your face in the header,
  the frame of your take beside each line, a green tick drawing in. A progress card shows frames of your take. A
  terminal or a chat with no logo gets no card, and the check fails any words-only card that gets through.
- Animations install themselves: an editor set up before the motion tools existed installs them on the first edit
  (a few seconds). If they cannot install, the edit says once that animations fell back.

- Skills lists every skill that helps with an edit, from your own skills folder, the library's .claude/skills and
  your other plugins (named plugin:skill). A skill counts when its name or description is about video, captions,
  cuts, overlays, animation, thumbnails, sound or logos. The rest sit behind Not for editing at the bottom, which
  opens in place with the same rows.
- Update in Settings runs in the window without Claude. It updates ai-editor and creator-teardown, restarts the
  window on the new version and reloads the tab. It shows the new version, and the /reload-plugins line to copy
  until your Claude session runs on it.

- A Claude making a video can no longer edit the editor's own files. On the installed plugin a hook blocks
  Edit and Write inside it with a plain message, and Claude sessions the window opens get an Edit deny rule on
  the plugin folder. A checkout or fork you own is not blocked outside the window. The start, cut and
  style-edit skills say to report a wrong script and use a supported override instead.

## ai-editor 2.7.10, creator-teardown 2.7.10 (2026-10-14)

- Skills: every skill has a ⋯ menu with Hide from this list and Delete. Delete moves the skill to the Trash, only from
  your own skills folder, and says which styles use it. Skills that don't edit video sit under Other skills. A style
  whose skill was deleted says so and lets you pick another skill or archive it.

## ai-editor 2.7.9, creator-teardown 2.7.9 (2026-10-14)

- Go back to a draft now undoes the fixes made after it, so a zoom you brought back stays. Prep never changes the
  style you picked. Only notes you tick "Keep as a rule" become rules, with no question, and styles go by their
  names. The cut keeps your opening hook unless you said it again later.
- Card edit keeps its pace: a card about every 2 s, none on screen under 1.2 s, lists at caption size and photos
  at their own shape. A note is tagged with what you clicked and quotes the caption on screen then.
- The Making count in the editor hides at 0 and counts every video being made. "Making draft 2" names the right
  draft. A style with no zooms says "No zooms". One name for the preview, one row per open question, and the
  sample offered once.

## ai-editor 2.7.8, creator-teardown 2.7.8 (2026-10-14)

- The style you pick is always used, whichever Claude takes the video. Each question goes only to the video it is
  about, named on the card, and never falls back to the Terminal while a page is open. Each new video gets its own
  Claude. "Made in" leaves out time spent waiting for you.
- Buttons no longer get rebuilt under your cursor, and the first Download click works. Drafts have one name
  everywhere. The sample does not count as your first video. Plainer words, and no check output in Claude's notes.

## ai-editor 2.7.7, creator-teardown 2.7.7 (2026-10-14)

- The Card edit and 50/50 samples have a real picture and an example video, both from their own edit of the
  public sample take (the one "Try it with a sample video" uses): a frame with a card fully in, the speaker's
  eyes open and the caption on, cropped around a focus point so the card stays inside every shape it shows
  in. On Pick a style and the Styles list, hovering or focusing the card plays the 12 s example muted (a small
  play mark says it is a video). The style page has the example as a player at the top. The 50/50 sample no
  longer uses a stock photo. Motion design keeps its drawn board and has no example: it is a wide style and
  the sample take is vertical.
- `thumbs.py make <edit> <style folder>` picks and crops that frame and cuts the example (720p, under
  3 MB) from any finished edit, for new samples and styles built here. It skips blinks and half-shut eyes
  (the face finder's eye points, judged against the speaker's own usual openness) and prefers a built card
  to a lone logo. Creator styles keep the creator's account picture.
- Easier to change an edit. Click a card, caption, title or zoom on the video, or select words in the
  transcript, and the note starts with what it is ("Card at 0:04: the tiktok.com page on "reels"."), timed to it.
- Each draft shows "Changed in this draft": every note with Claude's one-line answer, then everything else that
  changed (cards swapped, removed or resized, zooms, caption words and size, the title, the music, words cut or
  put back). Click a line to jump there.
- The Drafts tab plays any draft at the same moment, compares two side by side, and goes back to an earlier draft
  in one click: its files and video return as a new draft, with no wait for Claude.
- "No zoom here" stays fixed when the edit is planned again, and a draft no longer opens with its notes unanswered.

## ai-editor 2.7.6, creator-teardown 2.7.6 (2026-10-14)

- No footage handy? "Try it with a sample video" on the Welcome screen, on Make your first video and in Getting
  started runs the whole flow on a public sample take, with no keys and no questions: the cut, the preview, the
  finished video and Download in about three minutes from a fresh install.
- Plainer words on every screen. "Stills" is now the preview, a "round" is a draft, and "Approve and render" is
  "Approve and make the video". Every empty page has one button that says what happens.
- Setup no longer breaks when a first video starts while it is still installing: one Claude installs, and the
  model and render browser downloads no longer clash.

## ai-editor 2.7.5, creator-teardown 2.7.5 (2026-10-14)

- Videos are made faster, and look the same. Transcription starts the moment you add a clip on New video, while
  you pick a style. The edit renders in the background while you look at the stills, so Approve with no notes has
  it ready (lower priority, and not on battery). Pages and logos captured for one video are reused by the next for
  7 days. The renderer warms up when you add a clip, not on the first stills.
- The finished video says how long it took, with real times only: "Made in 6 min (cut 3:10, edit 1:40, render
  0:52)". Every stage's time is in `edits/<name>/timings.json`.

## ai-editor 2.7.4, creator-teardown 2.7.4 (2026-10-14)

- Claude's questions reach the right video: each one shows only in its own video's editor, waits there if the
  tab is in the background (the tab title says "(1) Claude is asking"), and Home shows "Claude is asking about
  <video>" with Open.
- Picking a style for one video no longer changes your default style.
- Music: a style or creator that uses music gets a bed under your voice, and the checks fail if it renders silent.
- A renamed style shows its new name in the editor, the teach box and download names.
- The first video goes through "Add images or links". During setup you can start "Analyse a format" straight
  away, and Getting started counts only finished steps.
- Spoken lists, numbers, steps and before-and-afters become motion clips within the style's Motion setting.
- Full-frame scenes fill the frame on a light ground, the creator's accent colour and second face show where
  they use them, and cut-away grounds keep the creator's brightness.
- Smaller fixes: Modal "Later" works, the setup timer counts from the start, no stuck "Still coming" spinner, a
  fresh My style shows no numbers, the editor is centred on a phone, Check lists the motion tools and cutout model.
- "Try it with a sample video" on the first-run Home and in Getting started. It downloads the repo's public
  sample take and runs the real flow on it: the cut, the editor, the preview and the finished video, in the Card
  edit sample style. Its transcript, cut and visuals ship with the editor, so it needs no keys and skips
  transcribing and checking. It shows as "Sample video" in Your videos and can be removed like any video.
- Plainer words on every screen: no editor jargon, one idea a sentence, buttons that say what happens, and an
  empty state with one button.

## ai-editor 2.7.3, creator-teardown 2.7.3 (2026-10-14)

- Captions follow a creator's typography: the share of lines in their accent colour (on keywords), a second
  lighter or serif face, big keywords at their size, and two-line stacks. No box or stroke unless the creator
  uses one: a soft shadow or a soft band instead, one treatment for the whole video. A creator who is often off
  screen gets more full-frame cut-aways, with your face back within 8 seconds. match.py scores these too.

- A note like "always use fewer zooms" is offered as a rule for the style ("Keep as a rule for My style"). Each
  rule Claude saves shows as "Saved to <style>: <rule>. Undo" on the editor.
- Every style page lists its learned rules with the day and the video each came from, and Remove. A skill
  style lists the rules in its skill's own file.
- New Skills page in the sidebar: your video skills, the styles that use each, and Use as a style, Improve with
  feedback, Open the file, Show in Finder, Make a new skill.
- A style page shows "What runs": the cut, real logos, animations and the edit, with logos and animations
  switchable per style.
- "Fewer zooms" now gives fewer zooms: a zoom rate you set is no longer filled back in on long sentences.
- Claude's question for a video reaches that video's editor only, even when its tab is in the background: the tab
  title says "(1) Claude is asking", and Home and the sidebar's job card show "Claude is asking about <video>" with
  Open. It no longer lands in another video's editor or only in the Terminal.
- A video with no music settings gets a music bed when its format uses music in most videos, and the edit's checks
  fail a music style that plans or renders silent.
- Lists, numbers, steps and before/after lines become animations even when another card was planned there, within
  the style's animation amount.
- Picking a style for one video no longer changes your saved style. Only Make default does.
- A renamed style shows its new name everywhere in the editor: "Teach <name>", the receipts, downloads.
- The first video goes through "Add images or links" like every other. While setup runs, Home offers Analyse a
  format at once, and Getting started counts finished steps.
- Small fixes: Settings > Modal > Later works; Check lists the animation tools and the cutout model; a developer
  copy says "update with git"; the first edit says "The edit is ready"; captions show their keyword colour; a fresh
  My style shows no made-up numbers; the editor's video is centred on a phone.
## ai-editor 2.7.2, creator-teardown 2.7.2 (2026-10-14)

- New sample style: Motion design (16:9). One dark board the camera moves across, silver-rimmed tiles with real
  logos landing on your words and joined by flowing lines, questions that sit centred then rise into the heading,
  a few overlays alternating sides, and simple sound cues from the editor's own kit.
- Styles from a creator follow them more closely. The analysis now sees jump cuts on a fixed camera, measures 2x
  punch-ins and caption colours correctly, finds cards above a close-framed head, and records the colour grade;
  the edit now uses the caption side, zoom rate, cut-aways, title at the open, music choice and impact sounds it
  measured. `creator-teardown/scripts/match.py` scores an edit against the creator, feature by feature.

## ai-editor 2.7.1 (2026-10-14)

- Video cards say whose turn it is: "Your turn: watch the cut", "Your turn: approve the stills", "Your turn: watch
  the edit". Done only after you approve the final edit. Home and Your videos count the same way.
- Settings > Check runs in place. The old five-step setup screen is gone, and the logo, Home and Getting started
  always take you somewhere.
- Works on a phone-width window: no text one letter per line, the keys box no longer collapses below 1180 px,
  and the style page stacks.
- A style's name shows the same everywhere after a rename. "Use your own skill" works with its suggested name.
- Green only means done. The video shape follows the clip you picked. No fixed time or cost estimates, and no
  stock photos of strangers in place of a creator.
- The nextwork-editor command is only ever pointed at the installed plugin, never at a copy someone is testing.

## ai-editor 2.7.0 (2026-10-14)

- Motion graphics built for your video. A new `motion` skill gives each moment that needs an animation (a number,
  a list, steps, a before and after, an app in use) its own clip: one agent per clip, all built while you review
  the cut, each checked (lint, transitions, a frame-by-frame motion check), rendered and placed on its word so
  the motion finishes before the card leaves. A clip that fails its checks falls back to the old template, so a
  video never breaks. Setup installs HyperFrames and GSAP from npm once. It uses more Claude tokens than the
  templates (about 100k per clip); the style page's Motion setting turns it down.
- The style page has a Motion section: None, Some or Lots, a switch for each kind of animation, and the look.
  Animations you approve go to your own library, with Use again, Archive and Delete. A note on one clip in the
  editor rebuilds only that clip and re-renders only that part of the video.
- New sample style: 50/50. The visual owns the top of the frame and you the bottom, on a paper ground, with a
  panel version and a cutout version where your head breaks out of the card. Your face is back within 8 seconds.

## ai-editor 2.6.12 (2026-10-13)

- Claude's questions show in the video's editor, with "Claude is asking you something" in the header. Esc folds
  the question into a bar that reopens it.
- The editor has a Download button once the edit is approved. Files are named "<video> - <style>.mp4".
- No model downloads in the middle of an edit. Setup states a model's size and the free space first.
- Format warnings from an analysis show on the style page. Music follows the creator unless you changed it.
- No render question when no cloud is connected: it renders on your computer and says so.
- Update leaves a developer copy (a git checkout) alone.
- A cut whose last source frame is stamped late no longer comes out one frame short.
- A new sample style, **Motion design**, for wide videos. One near-black canvas a camera drags across. When you
  name a tool, a dark tile with a silver rim and its real logo lands on the word, joined to the last by a dashed
  line, under a heading in your words. A question you ask sits big in the middle, then the camera pans down and it
  rises into the heading. Between boards you have the whole frame, the camera easing in and moving you left or
  right, so each animation lands on the other side. Soft sound cues on the moves, two whooshes a minute at most.

## ai-editor 2.6.11 (2026-10-13)

- Modal is one button. Settings (and the first-run keys page) has **Connect Modal**: it installs Modal, opens
  Modal's own login page in the browser (log in or sign up there), builds the render machine once in the
  background with each step shown, and says what this month has cost. No terminal, no Claude needed.
  **Test render** renders 5 seconds on Modal and shows the time. Errors are one plain sentence: not logged
  in, out of credit, the render machine did not build.
- The render question recommends Modal for a video over a minute once Modal is connected and quicker,
  the laptop otherwise. A saved choice is kept.
- Several videos at once, with nothing to set up: every video you make gets its own Claude in a new Terminal
  window straight away (one each when several clips become separate videos), unless a listening Claude is free
  to take it now. The editor and the video card say "Claude is working on this video in its own Terminal window".
  Where no terminal can open, the editor shows the command to run. The "Make it in a new Claude chat" button is gone.
- Add images or links on New video: paste web pages, X posts, YouTube, GitHub or docs links, or drop, paste or
  choose images (12 at most, under 15 MB each), each with optional "Show when I say..." words. They are saved with
  the video (`edits/<name>/assets/` and `assets.json`, on your computer only) and go in first, as cards on those
  words, before Claude searches for anything. The editor's notes have an "Anything to add?" line for more.
- Motion graphics are built for each line. The beats that need motion (a count, a list of notes, a before and
  after, a command running, a render, an easing curve, a flow) each get their own animated clip, designed for
  that sentence and landing each part on its word, built by one agent per clip while you review the cut. Every
  clip passes lint, a layout check, a frame-to-frame motion check and a look at its contact sheets before it is
  used; a clip that fails keeps the card template. New `motion` skill; `setup.py motion` installs its tools
  (under a minute) and `doctor` checks them. style.json `motion` sets clips or templates, how many and which kinds.
- A Motion section on each style's page: how many beats get an animation (none, some, lots), which kinds
  (counters, lists, flows, before and after, the app in use, curves, logos), and the look (palette and font) with
  a preview. It applies to the next video. A measured creator's style starts from their animation share.
- Animations you approve are saved, listed under Saved animations on the style page (Use again, Archive, Delete).
  A new video starts a matching beat from one, re-timed and changed for its words, never copied unchanged;
  archived ones are never used.
- A note on one animation ("make the counter bigger") rebuilds only that clip and re-renders only its span.
- A new sample style, 50/50: the visual owns the top of the frame and you the bottom, on a paper ground, an
  animation built for each line filling the top panel edge to edge, your face back full frame within 8 seconds.
  `layout.variant: "cutout"` makes your head break out of your card onto the paper. Each panel animation passes a
  ground and fill check and four frame-by-frame proofs (nothing clipped, nothing in the side rails, no two beats
  at once, every line on screen long enough to read).

## ai-editor 2.6.10 (2026-10-13)

- The cut renders at 1080p: a 4K take comes out 1080x1920 (or 1920x1080), never upscaled. The edit was already
  1080p, and a 4K cut took about four times as long to encode. `render.py --max 0` keeps the source size.

## ai-editor 2.6.9 (2026-10-13)

- Card edit: cards move. Most beats are now animations built from what is said: a like counter ticking with
  comments stacking (`likes`), a progress bar filling (`progress`), an easing curve drawing (`curve`), notes
  appearing line by line (`notes`), a before and after with an arrow (`side_by_side` `arrow`). Cards pop in,
  push or drift while up, and leave before the next one lands. They fill the band above the head and tuck
  behind the hair. A page is captured once, never cropped five ways.
- Card edit: a plain white title card opens the video on the chest (emoji kept), and a black "comment"
  pill (`cta`) lands on the ask.
- Captions never sit on the face: a caption line inside the head moves to the chin line, inside the reels
  safe zone. The Card edit's captions are plain white, no box, no shadow.
- A new default motion reference (`style-edit/references/motion-design.md`) for every style: built animations
  over static captures, big cards, real logos in brand colours, no blur, bounce or 3D tilt on entrances.
## ai-editor 2.6.8 (2026-10-13)

- The cut page opens sooner on long takes. The render starts encoding the kept parts while the judge reads,
  and a later render (after a judge fix, a verify fix or a review note) re-encodes only the parts that changed:
  on a 10-minute 4K take, a re-render after a judge change went from about 105 s to 29 s. The finished file is
  frame-counted once instead of three times. Reader cuts on takes over 5 minutes go straight in, highlighted,
  and the judge checks them, instead of a second wave of agents. The judge stops after 2 rounds, and the
  mechanical steps (build, render, verify, cut page) run as one command.
## ai-editor 2.6.7 (2026-10-13)

- Images in your answers. When Claude asks a question in the editor window, attach a picture to your
  answer with the paperclip, or paste or drop one on the question. For example a screenshot of how a title
  should look. Claude opens it before it carries on. Images stay on your computer, next to the edit.
## ai-editor 2.6.6, creator-teardown 2.7.1 (2026-10-13)

- Paste an Instagram profile to see its newest reels, as with TikTok and YouTube. It uses your own
  Instagram login from your browser, read on your computer and sent only to instagram.com. Not logged in,
  the window says to log in to instagram.com in Chrome and paste it again, or to paste reel links.

## ai-editor 2.6.5 (2026-10-13)

- Two videos at once. Make a video while Claude is making another, and a second Claude opens in its own
  Terminal window for it straight away, so both are made at the same time. The card says so. Before, the
  second video waited behind a button most people never saw.

- The stills open in the editor. After you approve the cut, the stills come back on the same page as the
  cut: one frame for each card, captions and zooms, over your sound, with notes and "Approve and render".
  Before, they were shown in the terminal and offered a raw plan page first. That page (the live preview) is
  now only for moving cards by hand when you ask for it.

- Make my video opens the editor straight away, on your clip, with every step of the cut beside it: done
  steps ticked, the one now with a spinner, the rest waiting, from what the scripts really report. The
  in-between "Making your video" screen is gone. The editor then carries on into the stills and the edit.

- A plan with no cards in a style that uses cards now stops at the plan check, with what to fix, instead of
  reaching you as an edit with nothing on screen.

## ai-editor 2.6.4 (2026-10-13)

- Pick a style: the cards are wide enough for their names ("My style" no longer wraps one letter per line)
  and their facts. The window no longer shows fixed time and cost estimates that real runs don't match.

## ai-editor 2.6.3 (2026-10-13)

- `nextwork-editor` always runs the newest installed version. It was fixed to the version it was installed
  from, so after `/plugin update` it kept opening the old editor. The window also repoints an older
  `nextwork-editor` the first time it starts.

- The trust question: the steps now name the right option ("Yes, I trust this folder") and say to press
  the down arrow first, because Enter alone picks "No, exit".

- Faster after you approve the cut: the background prep checks and fixes its own stills sheet, so Claude
  looks once and asks. Card stills are taken 0.7 s before a card ends, not during its exit.

## ai-editor 2.6.2 (2026-10-13)

- Connect Claude. When no Claude is listening, the window shows one button, **Connect Claude**, instead of
  "type nextwork-editor in Terminal". It opens a new Terminal window with Claude Code in your videos folder,
  allowed only the editor's own commands, and it picks up what you queued. One at a time: the window says
  "Opening Claude in a new Terminal window..." and, if nothing connects within a minute, offers Try again.
  `nextwork-editor` now opens that Claude too when the window is already open and nobody is listening;
  `nextwork-editor --window-only` opens just the window.

- Settings > Update always finishes. Claude runs the update itself, marks it done or failed on the page,
  and keeps listening. Before, the page could sit on "Claude is picking this up" after Claude stopped.

## ai-editor 2.6.1 (2026-10-13)

- Settings > Update now updates. Claude runs `claude plugin marketplace update nextwork` and
  `claude plugin update ai-editor@nextwork` itself, then asks you to type `/reload-plugins`. Before, it only
  told you what to type, and one of those lines said `/plugin install` instead of `/plugin update`.

## ai-editor 2.6.0 (2026-10-13)

- Two new skills. `logo-pack` gets the official, brand-colour logo of every company, app and tool named in a
  video, trims it, makes a transparent 512 px PNG beside the SVG, checks each one and shows them on one sheet;
  the edit picks them up and shows logos named together side by side. `skill-improver` turns a finished
  video's notes into one-line rules (with the reason and date) in the style or skill that made it, after you
  say yes; it runs the review page's "Teach your style from this video", and for a style that runs your own
  skill it writes into that skill's "Learned rules" with a short log.

- `skill-maker` helps you make your own editing skill: a few questions, one run without a skill, three test
  scenarios, a SKILL.md checked against the skill-authoring rules, a test in a fresh agent, then rounds of
  fixes with you. The skill plugs into the editor (your edit's files, the review page, the safe zone) and can
  run as a style (My styles > New style > Use your own skill).

- Auto-updates. Setup, Settings > Updates and the README show how to turn them on: type /plugin, open
  Marketplaces, pick nextwork, choose Enable auto-update.
  The repo's `.claude/settings.json` sets `autoUpdate` on the nextwork marketplace.
- Every video card has one layout, tall or wide: the picture on top (a tall video shows whole over a blurred
  copy of itself), then the name, the details, the status and the button at full width along the bottom. The
  buttons in a row line up. Done tiles and folders use the same picture area.
- See all on Home opens Your videos or Styles instead of growing Home.
- New folder sits next to New style on Styles and at the top of Your videos.
- Archive a style from its ⋯ menu to take it off Styles, Home and Pick a style without deleting anything. An
  Archived tab brings it back. Deleting a style moves it and its skill to the Trash.

- Every page in the window ends with space under its last row, so the last card or line never sits on the
  bottom edge of the window.
- Card edits show real things, never a card of words on white. In the Card edit style (and your own
  card-edit style) every card is a screenshot of the page or app named, framed round it to fill the band
  above your head, a logo on its own white card, your photo or an animation. Cards come at the style's rate
  (about one every 4 s) and tuck behind your head. New: a title pill at the top on the hook and the call to
  action, a running numbered list, and a red X over a card that does not apply. The style page's card Look
  dropdown is gone (the look belongs to the style), and Often now means 16 cards a minute.
- Skill styles. A style can point at a Claude Code skill (`"skill": "<name>"` in its style.json, or New style >
  Use your own skill). Its card says "Runs /<name>", its page shows the skill's description and the skills it
  calls instead of the caption, zoom, cut, card and sound controls, and making a video cuts it as usual, then
  runs that skill on the approved cut and puts its render on the review page. When the session doesn't have
  the skill, the window says so and offers the generic edit with the style's numbers.

## ai-editor 2.5.0, creator-teardown 2.7.0 (2026-10-13)

- Making the edit is faster and asks less. While you review the cut, the visuals, the plan and the stills
  sheet are made in the background (all free, on your computer), so approving the cut goes straight to the
  sheet. The audience and the names in a video are no longer asked: the first answer is used and the review
  page says which, and you change it by saying so. Where to render and whether to change the volume are
  asked once and saved. Claude no longer asks what to show before the sheet: it picks the real page and the
  sheet shows it.

- The Making the edit card names the style ("the Card edit style"), never its folder id
  ("@own-card-edit's style"). Steps made while you reviewed the cut show as done the moment you approve.

- Plan again no longer crashes on minimal captions with no stroke and no box, which left the old plan in
  place so a fix render changed nothing. A peak that is already in your take is a warning, not a fail
  that sent the edit into a render it could not fix.

- A Claude Code the editor opens allows only the editor's own commands (its scripts, ffmpeg, ffprobe,
  npx remotion), so they no longer ask Allow. The README has the same rules for a Claude Code you start.

- Style cards show their picture tall (4:5), centred on the face, and a wide frame whole over a blurred copy
  of itself. New face frames come from the middle of the video, where its captions and cards are on screen.
  A style's page lists what it was analysed from (each video opens in a new tab, and the creator's profile);
  new analyses keep that list in references.json. Menus open above everything, so a tile next to them never
  covers them, and cards no longer rebuild under the pointer while a video is being made.

- A first run happens inside the window: Home shows three steps (Set up, Analyse a format, Make your first
  video) with one Start setup, then setup's real steps and sizes, the two optional keys with the ElevenLabs
  key settings beside them, Analyse a format with link rows, the analysis's real steps, the format ready to
  rename, and a drop box for the first clip that goes straight to Pick a style with the new format picked.
  A Getting started block in the sidebar follows the real state (1, 2, 3 of 3) and goes once the first cut
  is ready. Wide folder tiles fit three across (four on a big screen).

- Styles is one list: every style is yours, and each card says where it came from (Built by you, Learned
  from your edits, From @creator) with its cut, zooms and captions as icon rows. Tabs filter it (All, Built
  by you, From creators). New style opens Analyse a format (paste 3 to 6 videos edited the same way, from any
  creators, or pick them from a profile's newest videos) or Build it yourself, which makes a new named style
  of your own. You can have several of your own and make any one the default. A style being analysed shows
  its real steps first in the list. A style's page shows it on your video with its captions, zooms, cut,
  cards and sound as option tiles, saved as you go. Delete and reset ask in a dialog. Style folders sit in
  the sidebar with the video folders. Pick a style has the same cards, the default first, and a Make it in
  a new Claude chat button where a terminal can be opened.

- The home window has a sidebar instead of the top header: cooked. and its pan, + New video, Home, Your videos
  and My styles with counts, your video folders (drag a video onto one to move it, with Undo), the job being
  made right now with its real progress, Settings and the light/dark switch. The panel button folds it into a
  rail of icons with labels (remembered in this browser); under 1100 px wide it is always the rail. Video cards
  show their state on a bar along the bottom: green and full with "Done. 2:14 long" and Open the editor, or
  black and part-filled with the current step and See progress. Finished videos are tiles in one row height,
  wide for 16:9 videos and tall for 9:16. Home, Your videos and Done show one row; See all opens the rest in
  place. Settings has its keys, updates, videos folder and theme in two columns. Done green is now #16A34A
  (#4ADE80 in dark).

- Vertical videos keep everything inside the reels safe zone: x 60-940, y 250-1440 of the 1080x1920
  frame, for every style. Cards, overlays, logos, captions and scene content no longer reach the top bar,
  the like and share rail or the caption block. The band above the head is now 74% of the width (it was
  92%) and starts at 13.1% down (it was 10%). Captions are at most 74% wide. `check.py plan` fails any card
  outside the zone, cards behind the speaker included, and captions that are too wide. Wide videos are
  unchanged. The x-height check on a sticker now measures it the way the renderer draws it (98% of its
  box, capture padding trimmed), not the older smaller fit, so a readable sticker in the narrower band is
  no longer refused.

- A sample style ships with the editor: Card edit. It shows in My styles and on Pick a style for every user
  under Sample styles, with no creator to copy first. Real image cards land 0.1 s before the word that names
  them, about 14 a minute, in the band above the speaker's head and tucked behind a cutout of it (matte.py),
  popping in from 54% in 0.23 s or on a hard cut, still while up, leaving on a cut. Captions are one white word
  at a time in TikTok Sans. It edits through the same style-edit path as a copied creator, its settings change
  on its style page like any other, and it cannot be deleted. A style.json can now ask for cards behind the
  speaker itself (`"behind": true`). Fixed: a creator's measured entrance longer than the card's lead (about
  0.17 s) hid the card for its whole life in the render.
- The review page is laid out as the approved editor design. A collapsed rail on the left (the cooked. pan
  tile, New, Home, Videos, Styles, a Making ring with the number of videos the home window is making,
  Settings, the theme switch) links to the home window's views; with no home window running those items are
  hidden. The top bar has "Your videos / name", the two stages (a finished stage ticks green) and Claude's
  status. The player, transcript card, transport and timeline sit under one stage line; a wide video plays
  across the top with its transcript under it. The notes panel is a plain 320 px column: notes with Edit and
  Delete under the words, "Sent" once sent, fixed notes in green with Claude's reply, Claude's steps with
  green ticks and a spinner, and Send and Approve stacked at the foot. While Claude works no button is
  black: Stop is outlined. The last approve turns into a green "Approved". Done green is #16A34A
  (#4ADE80 dark), with #15803D for small green text.
- A creator shows their own profile picture. When their videos are listed, creator-teardown saves the
  account picture as `creator-teardowns/<handle>/avatar.jpg`: YouTube's channel avatar from one
  `yt-dlp -J` call, TikTok's from the profile page. It replaces the frame from their top video on the
  style cards, Creators you copied, the style page and the copy's progress card (as soon as it is
  saved). Instagram, private accounts and no network keep the video frame. No new tools or keys.
- The editor is now called cooked. The home window, page titles, setup messages and docs use the
  new name. Its logo is a pan with three lines of sizzle: in a small tile beside the name in the home
  window header, as the browser tab icon of the home window and the review page, and at the top of the
  README (`docs/logo.svg`). The repo moved to nextwork-projects/ai-video-editor-cooked (old links redirect), and the
  install lines and update checks point there. Nothing to reinstall: the plugin is still `ai-editor`,
  the commands, settings folder (`~/.ai-video-editor`) and library folder (`~/Movies/AI Editor`) stay the same.
- Done is green in the home window, the same green as the review page: the ticks on finished steps and
  videos, "Saved. The key works.", the done step numbers and the Ready to watch / Ready to review dot.
  The current step, buttons and text stay black.

- Folders for Your videos and My styles. A row of folder tiles sits under the heading: name, how many are
  inside and two small pictures, then a dashed New folder tile (type the name, Enter saves, Esc cancels).
  Click a folder to see only what is in it, with "‹ All videos" or "‹ All styles" to go back. Move a video or
  a style in with ⋯ then Move to folder, or drag its card onto a folder tile; drag it onto the back link, or
  pick Take out of, to move it back. A toast says where it went, with Undo. A folder's ⋯ has Rename and
  Delete folder (what was in it goes back to All; nothing is deleted). Folders live in folders.json in the
  editor's home. Home still shows everything.

- Every video and style card has a ⋯ button on its picture, always showing, in Your videos (Now cards and Done
  tiles), My styles, Pick a style and the Home shelves. Videos and clips get "Remove from this list" (off the
  window, no file is touched) and "Move to Trash" (asks first). A creator's style gets "Delete style"; My style
  gets "Reset to default style", which clears your feedback changes after asking. Change image and Remove image
  moved into the same menu. The small Remove and Delete links are gone. A clip in Your videos can now be
  removed from the list too. Create a new style is a "+ New style" button on the Copied from creators row that
  opens the two choices in a window over the page (Esc, the X or a click outside closes it).
- The editor is now called Cooked Editor. The home window, page titles, setup messages and docs use the
  new name. The repo moved to nextwork-projects/ai-video-editor-cooked (old links redirect), and the
- The editor is now called cooked. The home window, page titles, setup messages and docs use the
  new name. Its logo is a pan with three lines of sizzle: in a small tile beside the name in the home
  window header, as the browser tab icon of the home window and the review page, and at the top of the
  README (`docs/logo.svg`). The repo moved to nextwork-projects/ai-video-editor-cooked (old links redirect), and the
  install lines and update checks point there. Nothing to reinstall: the plugin is still `ai-editor`,
  the commands, settings folder (`~/.ai-video-editor`) and library folder (`~/Movies/AI Editor`) stay the same.

## ai-editor 2.4.1 (2026-10-13)
- A creator shows their own profile picture. When their videos are listed, creator-teardown saves the
  account picture as `creator-teardowns/<handle>/avatar.jpg`: YouTube's channel avatar from one
  `yt-dlp -J` call, TikTok's from the profile page. It replaces the frame from their top video on the
  style cards, Creators you copied, the style page and the copy's progress card (as soon as it is
  saved). Instagram, private accounts and no network keep the video frame. No new tools or keys.

- Scrolling holds on the home window and the review page. The home window redraws every 1.5 s, and each
  redraw put every inner list (Your videos, My styles, a style's page, Settings) back at the top. Now a
  redraw with nothing new leaves the page alone, and one with something new keeps every list where it
  was. On the review page, after Send, each status line from Claude no longer pulls the notes list to
  the bottom, and the transcript's follow-along now also waits 3 s after Page Up/Down, the arrow keys,
  Home/End or a long scrollbar drag, not only after the wheel. The returning Home view is rebuilt as
  shelves: a header with the brand, text tabs (Home, Your videos, My styles) and the live status,
  Settings and theme on the right; then a drop box and the newest clips in one strip, 3 video cards (the
  whole card opens the editor), My styles as image tiles and Creators you copied as a 2-column grid.
  Nothing on Home scrolls from 1280x720 to 1920x1080: it shows fewer clips and styles when the window is
  narrower. Tiles keep their width with a short library, leaving space on the right, and an empty
  shelf says so in one line.

- My style gets a name right away. When it is picked on Pick a style, or its page opens, before the user
  has named it, the name is a field already focused with a suggestion selected ("Like @<creator>" when
  it started from a creator, else the computer's login + " style"). Typing replaces it. Enter or
  clicking away saves through the same rename as the pencil, so the skill folder, its description and
  every other style's "Not for" carry the new name. Esc keeps the old name. An empty name saves the
  suggestion. "My style" stays only when the user types it. The Make my video bar and the making page
  show the style's name instead of a fixed "My style". Style names can hold "@" anywhere
  ("Like @alexhormozi").

## ai-editor 2.4.0, creator-teardown 2.6.0 (2026-10-12)

- The review page teaches the style from each finished video. On round 1 of the cut and of the edit of
  the user's first 3 videos, one line says "Your first videos teach it your style. Leave notes on
  anything that is off: each video comes out closer." Got it hides it for good (`ui.json`, which the
  theme switch now merges into instead of overwriting). On the final approve (the edit, or a cut
  marked `final`) the panel shows "Teach <style> from this video": `wait` prints a LEARN block with
  every note of the session and its reply, Claude posts one-line rules with `review.py learn
  --propose`, the page lists them with checkboxes, Update my style or Not now goes back through `wait`,
  and `learn --done` saves the ticked rules with `styleskill.learn` into the style the edit used (or
  My style): "Saved to <style>. Next video uses it." No notes all session: "No notes this time. Your
  style stays as it is." Style cards on the home window add "Learned from N videos". Test: `review.py
  demo` (propose, pick, done, no notes, the notice count) and headless screenshots, light and dark.

- The review page shows the move from the cut to the edit. A tester approved the cut and nothing on the
  page changed while Claude spent minutes on captions, zooms and sound. Now a quiet line over the cut
  says "This is the cut. Captions, zooms and sound come next, once you approve it." and the button reads
  "Approve the cut and add captions". On Approve the button turns green ("Cut approved") at once, the
  stepper ticks The cut and makes The edit current, and the dimmed cut carries a "Making the edit" card:
  the style's name, a bar, the current step, a clock and, while rendering, minutes left. The panel lists
  the same four steps. The bar moves only on real reports: `review.py status --step
  captions|visuals|plan|render`, which `retakes.py captions`, `route.py beats`, `plan.py`, `edit.py stills`
  and `edit.py render` now post themselves (render with its log's percent) through `review.step()`, a
  no-op when no page waits on the edit. When the edit round lands the bar fills green and the page
  switches to it with "The edit is ready". Stop still works and takes the approve back (`round --stage
  edit` then exits 3). With no word from Claude for 15 minutes and no render log moving, the card says so
  instead of showing a bar. `review.py final` marks the cut as the finished video ("just the cut"), so
  Approve reads "Approve the cut" and no edit is waited for. review.json takes a cross-process lock file,
  since the style-edit scripts now write it too. Green marks only what is done,
  in light and dark. Test: `review.py demo` (steps in place, no-ops, Stop on the approve) and headless
  screenshots at 1440x900, 1280x720, 1920x1080 and 390x844.

- Two Claude sessions no longer mix up the window. A tester had one session editing and started a second
  in another terminal: the second session's questions showed up on her edit's page. Now each page and job
  knows its Claude Code session (`CLAUDE_CODE_SESSION_ID`, and the hook's `session_id`). A question goes
  only to pages its session works on, and the card names the job ("Claude (team-250k-general) asks"); no
  match, and the terminal box shows. A job remembers who took it: `status` and the scripts' self-reports
  from another session never write to it, and each session makes one video at a time. Make my video while
  Claude is busy offers "Claude is busy with <name>. Open a new Claude for this video", which opens a new
  Terminal running Claude Code on that one job (`home.py wait --job <id>`; Windows `cmd`, Linux
  `x-terminal-emulator`, else a command to copy). Your videos offers the same for a queued video no Claude
  is taking; when no window opened, the page shows the command to copy. A taken job with no report for
  15 minutes (its session stopped) is adopted by the next session that reports on it. A Claude Code
  without `CLAUDE_CODE_SESSION_ID` keeps the old behaviour: every question reaches the page. Closing a tab
  tells its server at once, so a question never waits on a closed tab, and the window's POSTs refuse
  other sites' pages (Origin check). Also, starting an edit no longer opens a second browser tab:
  `review.py serve` skips it when the home window holds that edit's job and goes there in its own tab. Test:
  `askhook.py demo` (two sessions, two pages), `home.py demo`, `review.py demo`, `progress.py demo`,
  `launcher.py demo` (the terminal command per OS, recorded, never run).
- A copied creator's style now reaches the edit. A tester copied @alexhormozi, made a video, and the edit
  looked nothing like him: no images where he puts them, captions boxed for contrast, a 2x punch zoom held
  16 s. Fixes: `profile.py style` uses the parts the user ticked (`<handle>-mine`, the same file the
  `edit-like-<handle>` skill and its corrections use) and keeps camera, face, hook and sound, which the
  blend dropped; it prints the style's skill, and start now reads its learned rules. The home page's
  "graphics" box also copies her entrance motion and layout (an older `-mine` gets them back from the study).
  `route.py beats` prints her cards a minute (under the user's own Cards cap, if they picked one; the default
  style's 4 a minute never caps a creator), kinds and place, and marks that many sentences `want`;
  style-edit gives each a real card there (the user's photo, a capture, their own clip). A creator with plain
  captions keeps a shadow or glow before any stroke or backing. Her punch zoom comes back out after about
  one of her shots. Vertical cards go in the centred band above the head, the only place `check.py plan`
  passes. New `style_check.py`, run at the end of every plan: one `style:` line per way the plan differs
  from her (caption size, place, words, case, font and plain look; zooms, cards, kinds and zone; sound cues
  and pans a minute), against her style with the style page's presets and the user's own changes laid over (user > creator > default). `sfx.py` no longer stops a
  plan on a loud take (the cues stay under -1 dBFS).

- Jev is gone: the editor no longer uses TypeSafe or asks for its key. On a real skit Jev marked
  0.44-99.8 s (85% of the video) as one retake, because skits repeat lines on purpose. `retakes.py
  propose` now writes `transcript.txt` and `candidates.md` (what code flagged) and Claude writes
  `spans.json` from them, as it did without a key; no `review.md`, `jev-usage.jsonl` or exit 4/5.
  `clips.py candidates` ranks by the measured features and Claude judges the shortlist. `route.py beats`
  leaves every pick null for Claude, and `route.py highlight` prints the page's sentences closest first.
  `product.py copy` and `pages` list without ranking. The TypeSafe row is gone from setup, the window's
  key rows, `keys.py`, README and the docs. A saved `TYPESAFE_API_KEY` line stays in the key file
  untouched and is never read; an old "typesafe" in later.json is ignored. Test: `test_retakes.py`,
  `clips.py demo`, `route.py demo`, `keys.py`, `setup.py demo`, `home.py demo`.
- The cut renders about 2.5x faster on a Mac and no longer crashes on iPhone footage. With FFmpeg 8 and 9,
  ffprobe prints a frame count as `16,` when the stream carries an ICC profile (every iPhone take, copied
  into each segment), and `render.py` failed on `int()`; it now reads the first number. The two whole-file
  frame counts decode on every core (`-threads 0`). A Mac that already decodes with VideoToolbox now
  encodes with it too (`h264_videotoolbox -q:v 65`, 4 spans at a time); if any step of that render fails
  (a span, the join, the frame check), the whole render is redone with x264, which Windows, Linux and
  `--no-hw` still use. A failed render no longer leaves its `cut_render_*` temp folder
  (24-66 MB) behind. The review page's copy of each round's cut is an APFS clone on a Mac (`cp -c`), not a
  full copy. `clips.py` reads ffprobe's `width,height` the same tolerant way. Measured on a 60 s iPhone
  clip cut to 42 s: 21.3 s and 68 MB before (with the parse fix alone), 8.7 s and 40 MB after, 44.9 dB
  PSNR between them. Test: `test_media.py` (the parse, a VideoToolbox render on a Mac, and a failed
  render cleaning up).
- Settings is two columns that fit the window, with no "Settings" heading. Each key shows its status
  (Verified, Saved but not checked, Failed with the reason, or Not set) and only its last 4 characters,
  with Check again, Replace and Remove. ElevenLabs shows the permissions to pick when you create the key
  (Speech to Text on, everything else No access, a credit quota) next to the link. Updates shows the
  installed and latest version, what changed and a Check now button. The videos folder has Show in Finder
  and Change. Light, Dark or System is on the page too. New routes `/key/check`, `/key/remove` and
  `/update/check`; key checks are kept by the key's last 4 characters, never the key.
- A review page keeps its address when its server restarts (same port when free, same token), so an open tab or a
  saved link keeps working. Before, every restart gave a new port and token and the open tab went dead.
- Add your script. New video in the home window has an optional "Add your script": paste it, or choose or
  drop a .txt, .md, .docx or .pdf (docx and simple PDFs are read to text with the standard library; a PDF
  whose words do not come out asks for a paste). A preview shows the first lines and the line count, with
  Remove. The PDF and docx readers are bounded (20 MB unpacked, no XML entities, linear tokenizing).
  Only the text is kept: `POST /script` (token, 1 MB file, 200 KB text) sends it back, and making
  the video writes it to `edits/<name>/script.md` and adds `script=` to the job line. The cut passes it to
  `transcribe.py --script` and runs the new `cut/scripts/script_match.py`, which lines the transcript up
  with the script and writes `script-match.md`: every take of each line, the last complete one marked
  keeper, and lines the script says twice (a Manager vs Intern skit with one actor and one voice) marked
  say-twice so both are kept; with more takes than copies, the ones between are marked ambiguous for Claude
  to place by order or voice, never cut as retakes. Off-script words are listed, never cut for that. It never writes
  `spans.json`. Rules in `cut/references/script.md`. Test: `script_match.py demo`, `home.py demo`.

  `/update/check` (at most one GitHub check a minute); key checks are kept by the key's last 4 characters,
  never the key. Saving or removing a key now takes a lock and writes a 0600 temp file that replaces the
  old one, so two saves at once no longer lose a key and a reader never sees half a file.
- The home window shows progress on its own. A tester pressed Copy and the window sat blank while Claude
  installed and ran the teardown, because steps only reached it when Claude ran `home.py status`. Now the
  long scripts report themselves while Claude has that job taken (a script never takes a queued job, so
  `wait` still hands it out): creator-teardown's
  `fetch.py list` and `transcribe`, `visual.py download` and `measure`, `look.py`, `graphics.py`,
  `gemini.py kinds`, `sound.py` and `report.py` post the page's step names with "video 3 of 7" and a bar;
  the cut's `join.py`, `transcribe.py`, `build_timeline.py` and `render.py` post the video job's steps.
  It is one `home.py status --if-active` call through `lib/ai_editor/progress.py` (creator-teardown:
  `scripts/_progress.py`, kept byte-identical), never fails or holds up a script (it gives up on the
  state lock after 2 s), and the same text as the newest step updates that row. Each report names its
  job: the cut scripts pass their edit folder and the teardown scripts the handle (`--key`), so with
  separate videos each video's steps land on its own job; a report with no key goes only to a lone taken
  job. Every view shows a live strip in the header while a job runs: a spinner, the
  newest step and a clock since anything last arrived; after 60 s with nothing new it says "Still
  working: <step>. First runs take longer.", or "Claude is not listening. Type nextwork-editor in
  Terminal." when no `wait` is running. `home.py` records `claude_seen` on every `wait`, `status`
  and self-report. Test: `progress.py demo`, `home.py demo`, and a real 3-video teardown run with no
  `status` calls, its steps landing on the page by themselves (screenshots every 20 s).
  Also on the window: every Your videos card and Home row opens that video's editor (click or Enter),
  shows the raw clip's frame instead of a dark box, and while it is made shows the current step with a
  clock and an "Open the editor" button. My styles and Pick a style group "Your style" and "Copied from
  creators" (newest first, "New" on one made in the last 24 h, "Made 3 days ago"); My style says it is
  used on every video, which creator it started as a copy of, and which numbers your feedback changed.
  A creator's card shows their own frame ("Their video") without the sample caption; My style never uses
  the creator's frame, and no preview draws the "how it looks" sample caption any more. Every "study" the
  user reads is now "copy". The first-run step 2 is "Pick videos in a format you like" (tab "Videos", six
  numbered boxes, "What counts as the same format?", a profile link as the smaller option), and the card
  on My styles is "Copy an editing style" with a "Copy this style" button. When creator-teardown leaves
  links out (`format.json`), the copy screen says "Using 4 of 6: 2 look like a different format (...)"
  and greys those videos. The light/dark choice is one setting for the window and every review page
  (`$AI_EDITOR_HOME/ui.json`, `POST /theme` on both, put on `<html>` before first paint; a click is not
  undone by a poll already in flight); before, each
  page's port had its own and a light window opened a dark review page. The review page header drops the
  word "review" and shows the video name in full beside Home, centred. Fixed: "to Nonex" in a zoom line
  with no measured scale, Done tiles breaking "today" letter by letter, and a style page heading
  breaking a handle mid-word.
- Review page: change the cut from its transcript, like Tella, right in the transcript beside the player.
  Cut words are struck and removed pauses marked. While the video plays the transcript follows it: the word
  said now has a soft highlight, played words are a step stronger, and the list keeps the word in view
  (it waits 3 s after the user scrolls by hand), on the cut and in Preview. A round's data file from before
  words carried raw times is rebuilt when the page asks for it (every word looked untimed, underlined
  and could not be edited). Each cut is flagged inline with its reason (a soft red
  band: Filler, Retake, False start, Your cut, Cut with a pause, Pause 1.2s): the tick keeps it, the cross
  brings it back. Selecting words shows one dark pill: Restore, Copy (to the clipboard), Cut; Backspace or
  Delete cuts, Cmd/Ctrl+Z undoes the last change. Changes wait, highlighted, until Apply. Preview plays the
  raw take skipping every cut range plus the pending changes (checked each frame), so the result is heard
  before any render. Apply rewrites `spans.json` (restored words leave their span; cut words get a `manual`
  span, merged with any span they overlap) and `wait` prints `EDITS ...` so Claude rebuilds, renders,
  verifies and opens the next round. Words the pause trim took can be restored now, and a removed pause put
  back: they go into a new `keep.json` that `build_timeline.py` leaves in. Every change is checked with
  `build_timeline.py`'s own span check before it is written (atomic, one Apply at a time); a hidden `(cough)`
  span is never swept in; untimed words count the same as in the build. Stop puts the old files back only
  over what Apply wrote; `round` refuses while stopped, and send and approve wait until Claude has the
  changes. Read only on the edit stage. Notes Claude resolved now show green ("Done in round N"),
  left-as-is notes grey, and the Notes tab counts "2 done · 1 open". Test: `review.py demo`,
  `test_build_timeline.py`.

- A creator's style now copies one editing format, not a blend of everything they post. After the
  visual and look passes, `format_check.py check <handle>` gives each video a few measured features
  (frame: full, letterbox, split or 16:9; talking head, two people, screen recording or b-roll; words a
  caption, caption height, size and case; median shot length; length), groups the videos that match,
  keeps the largest group (a tie: the higher median view multiple) and writes `format.json` with each
  differing video and why. When the kept group is 3 or more and a majority, the others move to
  `video/left-out/`, so style.json, look.md, graphics, sound and the page come from the kept format only;
  style.json records `format` and the style's skill says it ("copying their talking-head videos with word
  captions"). With 1-2 videos or no majority nothing moves and the user is asked for more videos of one
  kind. A profile run picks videos of the creator's usual length (within 2x of the median) and measures 2
  spares when the profile is big enough, about 1 min more at worst; pasted links are all measured and the
  user is told "Using 4 of 6: 2 look like a different format". `visual.py measure` keeps each video's
  measure until the video or the measuring code changes (`--force` measures again). Without a face
  detector the face share is recorded as not measured instead of 0. On 5 public Shorts (3 Ali Abdaal
  talking heads, 2 Fireship), the check put the 2 Fireship videos in their own groups and split off one
  talking head with top-of-frame sentence captions; 2 of 5 is no majority, so nothing moved. Test:
  `format_check.py demo`, `report.py demo`, `fetch.py demo`, `visual.py demo`.
- The first edit is as fast as the ones after it. Setup now pays the one-time costs the first edit used to:
  `install-all` adds "Warming up the editor" (the first load of OpenCV, onnxruntime and faster-whisper, and
  one test frame through the renderer, which builds its cache and starts the render browser once) and
  downloads the 15 MB cutout model for cards behind you. On a fresh install with a 20 s 4K take, the first
  edit took about 110 s against 88 s for the second before (face finder 16.6 s against 2.0 s, stills
  17-31 s against 14 s, verify 12.2 s against 9.6 s); now 66 s against 71 s. Both new steps are optional:
  if one fails, setup still says Ready and the first edit does that work as before. A model that still
  downloads during an edit (a transcription size picked later, the cutout model if setup could not fetch
  it, the renderer after an update) shows on the window's video job as "Downloading the cutout model,
  first time only" with "12 of 15 MB", and on the review page's Claude panel. `setup.py warm` runs the
  warm-up alone. Test: `setup.py demo`, `models.py`.
- The style page has ready-made presets, laid out as in the I4 design and fitted to the window. Captions:
  Plain (white TikTok Sans, the default), Bold, Karaoke and Minimal, plus every file in
  `<library>/custom/captions/` and a copied creator's own captions ("Theirs"). Each tile is a real still from
  the StyleEdit composition on a frame of the user's newest raw take with five words from their own
  transcript (a demo photo and "I will push these changes" when there are none), rendered in one bundle in
  the background and cached by everything that changes the picture (at most 60 files, none older than 7
  days). The big preview shows the picked one; drag its dashed box to move the captions (only the big
  preview renders again), and a size slider sits under the tiles. Custom caption files are checked: a key
  that is not a caption setting, or a bad value, is dropped with a warning. Zooms: None, Smooth (0.8 s push
  at 1.18x, a zoom change at least every 5 s) and Punchy (1.15x snap, about 6 a minute). Cut: Relaxed / Natural /
  Tight (0.25 / 0.15 / 0.12 s pauses) with "Play 5 s of your video, before and after", cut from the newest
  edit's raw take with that pause rule. Cards and graphics: on/off, Rarely / Sometimes / Often (at most 2 /
  4 / 8 cards a minute; the default style is Sometimes, a copied creator's style has no cap until the user
  picks one; plan.py names every card it leaves out) and the card look. Sound: effects and background music.
  Each section says "you changed this" or "from @creator" and has its own Reset. Every pick is saved as a
  correction through the style's skill (`captions.preset`, `zoom.preset`, `cut.max_pause`, `cards.on`,
  `cards.per_min`, `look.preset`, `sfx`, `music`), and plan.py applies each one (`presets.py`; a demo check
  per preset in `plan.py demo`). Caption presets are JSON files in `plugins/ai-editor/presets/captions/`;
  the onboarding caption answers use the same files.
  Changed for existing users: the default style's zoom block is now the Smooth preset (`per_min` 3 instead
  of 9.5, with the same 5 s longest hold, push, 0.8 s and 1.18x). On most takes the hold rule still lands a
  zoom change every 5 s, so edits look the same; long sentence-free stretches no longer get the extra
  changes the old rate added. The default style now lands at most 4 cards a minute ("Sometimes"); plan.py
  names each card it leaves out. A caption answer from onboarding (bold, karaoke, minimal) is now the whole
  preset, so its size and TikTok Sans replace a copied creator's measured caption size and font.

## ai-editor 2.3.0, creator-teardown 2.5.0 (2026-10-12)

- First run opens the editor's window first. Before, a new install went straight to several minutes of
  installs in the terminal and the window never opened. Now the window opens at once (it needs nothing
  installed, and runs on a Mac's built-in Python 3.9 too) and `setup.py install-all --report` installs the
  Python packages, the transcription model and the renderer behind it, never asking. The window shows one
  "Getting your computer ready" bar with "Now: <step>", real progress (packages, model MB, renderer
  packages) and the tool rows under "See details". "Next: pick a creator" works during the install; "Start
  the cut" waits for the tools and says so. A failed step is shown with its fix and the steps that do not
  need it still run. The session-start check tells Claude to do this on a first run; setup no longer asks
  a question before opening the window. A clean install took 48 s here (packages 7 s, model 29 s,
  renderer 9 s, with a warm npm cache).
- Gemini keys that start with `AQ.` are accepted. Google AI Studio has issued them since mid-2026, and the
  key check refused anything not starting with `AIza` before sending it. Calls already send the key in the
  `x-goog-api-key` header, which Google's docs give for both key types.
- Saving a key, transcribing and every other web request now work on python.org's macOS Python before
  "Install Certificates.command" has been run. They failed with `CERTIFICATE_VERIFY_FAILED`. Every HTTPS
  call goes through `lib/ai_editor/net.py` (creator-teardown: `scripts/_net.py`), which still verifies
  certificates and adds trusted roots: certifi when importable, else the editor venv's certifi bundle by
  path, else the OS bundle (`/etc/ssl/cert.pem` on macOS). A certificate error now says "fix my
  certificates" instead of the raw error. Doctor has a "secure web" row, and `setup.py certs` is the
  cleaner fix. Test: `net.py demo`, `setup.py demo`.
- Home window: several creator links are easy to add. Each pasted link becomes its own row with the app's
  logo, a short form of the link and a remove x; pasting several at once splits them; Enter adds, Backspace
  on the empty box removes the last; a profile link stays one row and shows the profile. The count shows
  ("3 videos. 5 or more gives a truer style."). On the first-run creator step and on "Copy a creator".
  Style previews show a real person under the style's caption: the image you chose for that style, else
  your newest raw take (never a finished render, its own captions clash), else one of three Unsplash demo
  photos (`demo/CREDITS.md`). Empty spots (recent clips, Your videos, Creators you studied) show a marked
  example. Styles can be renamed (pencil: the name and its skill, `/fast-cuts`), given a "Use it for" line,
  given their own preview image ("Change image"), and deleted (studied creators; confirmed in the page, the
  measured videos only if ticked). Every rename or Use-for edit rewrites all style skills' descriptions, so
  each one names its own phrases and the other styles under "Not for". Dark mode (follows the system,
  sun/moon switch). A clearer Home button here and on the review page; no page label beside the name;
  fewer helper lines; no "For power users" box. Settings shows the version and, when GitHub has a newer
  one, its first changelog lines and an Update button (`JOB update`). New video: dragging files shows "Drop
  to add" over the window; each file is a card at the front with its copy progress, is picked once in, and a
  toast names it; a wrong file says so on its card. Each clip has a menu: "Hide from this list" (scanned
  clips) and "Move to Trash" (confirmed in the page; Trash or Recycle Bin, never a permanent delete). Your
  videos: "Remove" moves that edit's folder to the Trash after a confirm. Live reload: the window and the
  review page reload themselves when their page changes, and the servers restart on the same port when
  their Python changes (`live.py`). Test: `home.py demo`, `styleskill.py demo`, `live.py demo`.
- Your changes survive updates: `<library>/custom/` holds your own rule files (`rules/*.md`, printed by
  `taste.py show` so every skill follows them), caption styles (`captions/<name>.json`, on with
  `taste.py set captions.preset <name>`), template defaults (`templates/<type>.json`) and the cut critic's
  rubric (`prompts/judge-rubric.md`). The editor reads them before its own. Settings shows the folder with
  Show in Finder. The improve skill only edits the plugin's files in a repo checkout with
  `AI_EDITOR_MAINTAINER=1`; everyone else's changes go to custom/ or taste.json. Docs: `docs/customise.md`.
  Test: `custom.py demo` (a user file still wins after the plugin folder is replaced), `plan.py demo`,
  `judge_cut.py demo`, `taste.py demo`, `improve.py demo`, `home.py demo`.
- Change the editor itself and still get updates: fork the repo, install the plugin from your fork,
  and say "update the editor". The new `update` skill finds how you installed (official plugin, your
  fork, or a plain clone). On a fork it shows what the update brings and which of your files it also
  touches, makes a `before-update-<date>` branch, merges, runs the fast self-checks, and rolls back
  if they fail. It never pushes, stashes or deletes a branch. README "Want to change the editor
  itself?". Test: `update.py demo`.
- Sourced proof in the style edit: when a line names a person and what they said, `source.py quote` finds
  the second they say it in a YouTube video (from its auto-captions) and `source.py clip` downloads only
  that part into a `video_card`. X posts fall back to the public fxtwitter API when X's embed endpoint
  returns nothing. Every clip and post is credited in `credits.txt` (url at that second, channel, date),
  which `chapters.py --intro` puts in `description.txt`. Free, no keys, no login. Test: `source.py demo`,
  `chapters.py demo`.
- Cut quality: a script (`transcribe.py --script`, or `--keyterm Name`) now spells its names, product
  names and jargon right: up to 100 picked terms go to ElevenLabs Scribe as keyterms (about 20% more on
  that request) and into Whisper's prompt. Each approved cut adds one line to `metrics.jsonl` in the
  editor's home (lengths, judge precision; `taste/scripts/learn.py` adds false cuts), and `trend.py tally`
  shows the false-cut trend. `verify_cut.py` now lists joins that land inside loud speech;
  `splice_check.py <edit> --fix` moves each to a quiet trough within 0.12 s and says what moved.
  Test: `transcribe.py demo`, `trend.py demo`, `splice_check.py demo`.
- Letterbox layout: `plan.py --layout letterbox` (or `"layout": {"mode": "letterbox"}` in style.json) turns a
  landscape take into a vertical reel: a black 9:16 frame, the take as a centred band, a lowercase title
  above it (`--title`, else the first sentence), captions one word at a time in the band (yellow unless the
  creator highlights in another colour), and one of your own photos or a capture beside your head over the
  opening line. All of it inside the reels safe zone. creator-teardown's look pass picks it for a creator
  whose videos are letterboxed (a 16:9 band between black bars). Test: `plan.py demo`, `look.py demo`.
- Review page: while Claude is making a round (it ran `status`, `round` or `resolve` in the last 15 min) the
  page says "Claude is working. Notes you send now are next." instead of "Claude is not listening".
- Claude's questions in the window: when Claude asks a question (AskUserQuestion) and the home page or a
  review page is open in front of you, the question shows there with its options, an Other box and
  "Answer in Claude Code instead". Several questions show one after another; the tab title says
  "(1) Claude has a question". No page open, or no answer in 10 minutes: the terminal box shows as before.
  Permission prompts stay in the terminal. Test: `askhook.py demo`, `home.py demo`, `review.py demo`.
- Study a creator from links: paste one or more video links (TikTok, YouTube or Instagram) instead of a
  profile, on the first run and on Pick a style. The window lists the links, names the creator when every
  link shares one, and says that 5 or more gives a truer style. Test: `home.py demo`.
- Home page dashboard: **Home** from every page. Returning users get a Home tab beside New video, Your
  videos and My styles (always shown, also during New video, Pick a style and Making). Every first-run
  step has a Home button in the header, and the "ai editor" name goes Home too: the dashboard once set
  up, else step 1. The header says "Making N videos" while any are being made.
- Your videos: what needs you now as cards (ready to watch or being made, with a plain line and Watch
  and review), finished videos as a grid with a filled green tick and Download. The library shows as
  "Movies › AI Editor" instead of a full path (`/library` gives `place`).
- Settings: the optional keys and Modal sit on the page (same rows and checks as setup), with a box of
  plain-word prompts to copy into Claude Code. The style page says where the style started and how
  many things you changed, and no longer shows the skill file's path. Creators on Home open their
  style page and mark the one My style started from. "Build it yourself" opens My style's page.
- Layout fixes at 1100 px and on phones: the style page's side panel moves under at 1100, key rows
  stack in Settings, no words break mid-word, first-run panels are no longer cut off on phones.
  Test: `home.py demo`.

- My styles: every saved style (My style and each studied creator) is a card with its real numbers
  (measured, with that style's corrections) and its skill name. A style's page changes caption size,
  words and height, zooms, cut and sound effects with a live frame; each change is a correction at
  that style's scope (`styleskill.learn`: its `style.overrides.json`, or taste.json for My style, and
  the skill's "Learned from your feedback"). The page lists those rules with counts and a Forget
  button, opens the skill file, and takes "Tell it what to change" in plain words as
  `JOB style-change`, which Claude turns into rules at that scope. Test: `home.py demo`.
- Review page: a **Home** button back to the editor's window at its fixed address (same tab), or a
  plain line saying to type `nextwork-editor` when it is not running. **Move to playhead** is gone.
  A note left on the last frame keeps its still (`grab` seeks from the end). Test: `review.py demo`.
- Home page setup step: real brand marks (Simple Icons, CC0, and TypeSafe's own mark) beside each
  tool and key, one colour, vendored. The key file path is shortened in the middle, and a stopped
  editor reads "The editor stopped. Run nextwork-editor to start it again."

- `nextwork-editor`: one command opens the editor's window. `setup.py install-launcher` puts it on the
  PATH in a user folder (no sudo; `uninstall-launcher` takes it and any PATH line off). It starts
  Claude Code in the library with the first prompt `/ai-editor:start open the home page`, or reopens
  the page when it is already served. Permissions are never bypassed. Test: `launcher.py demo`,
  `setup.py demo`.
- The same window every time: the home page serves on port 47821 (the next free one when taken,
  remembered) with one token per install (`home/token`, 0600), so the address can be bookmarked.
- One library for every video: `~/Movies/AI Editor` on a Mac, `~/Videos/AI Editor` on Windows and
  Linux (`AI_EDITOR_LIBRARY`, or Settings, to move it). The page, its jobs and the skills work there
  unless the user names a project folder. `review.py start` records each edit folder, so edits made
  elsewhere stay listed. Test: `library.py demo`.
- Returning users land on Home: their videos with status (being made, ready to review, done), the
  review page and a download for each, My style and the creators studied. **New video** is two steps:
  pick clips (the library's videos, files picked before, and, once turned on, recent clips from
  Movies, Desktop and Downloads; **Choose files...**; drop anywhere), set their order, one video
  joined or separate videos, tall or wide; then **Pick a style**, each shown on the user's first clip
  with only measured numbers, or create one by copying a creator (the cut starts while the study
  runs). **Make my video** queues one JOB (several clips as `takes=`) or one per clip. Settings shows
  disk use and **Clear working files** (render chunks, sound caches, review copies older than the
  last two; asks first). Test: `home.py demo`.

- Every saved style is a skill, and feedback edits that skill. A finished creator study, a blend and
  the user's own style each get a thin skill in `~/.claude/skills` (a project's `.claude/skills` when
  it has one): `edit-like-<handle>` or `my-style`, with triggers ("edit my video like @handle",
  "/edit-like-handle"), how to run the editor with that style (`profile.py style --from`), what it
  copies, and "## Learned from your feedback". Review notes and taste corrections take a new scope,
  **This style (@handle)** (`review.py learn --scope this-style`, `taste.py add --style`), offered
  first when the edit used a creator's style (`edits/<name>/style.json` now records its `source`).
  The setting goes to `style.overrides.json` beside the creator's style.json, never into the measured
  file, so a re-study keeps it. Order: measured style < taste.json < this style's overrides < this
  video. The rule becomes one bullet in that skill with its count, last date and regressions, and
  still counts in `taste.py report`. The home page shows the style's skill on "Your skill".
  New `lib/ai_editor/styleskill.py`. Tests: `styleskill.py demo`, `taste.py demo`, `review.py demo`,
  `plan.py demo`, `profile.py demo`.
- Cut: a kept span under 0.2 s stays when a kept word starts in it (a house take's 0.167 s "30," was
  being cut). Only a span with no word in it, such as the one-frame head flash, folds into the cut.
- The home page: first run in the browser. `home.py serve` opens it (127.0.0.1 only, a random token
  and a SameSite cookie, as on the review page). Five steps: setup (doctor's tool checks and the
  optional keys), pick a creator, study their videos, your skill, your video. Keys typed on the page
  go through `keys.py`: the prefix check, one free test request, then the key file. A key is never
  written to the page's state, a job or a log, and never shown back. Pasting a handle or profile
  link names the platform (`links.py classify`) and lists their top 5 and 2 median videos with
  thumbnails (`fetch.py list`, free). **Study their videos** queues a job; `home.py wait` hands it
  to Claude as one line (`JOB teardown @handle platform=youtube take=captions,pace`), Claude runs
  creator-teardown's quick mode and reports each step with `home.py status`. Every number on the
  page is read from the teardown's own `style.json` and `videos.json`; a part not measured shows as
  empty. **Build my skill** runs the skill-handoff gate and shows the skill, five prompts to copy
  and the tools that would help, or "no separate format yet: your style is saved". **Start the
  cut** hands the dropped video to start and links the review page. `start` and `setup` offer the
  page first. Test: `home.py demo`.
- `fetch.py list` keeps one thumbnail URL per video in `videos.json`.
- New `overlays` skill: change the visuals of an edit after it is rendered, one beat at a time. Move,
  resize, swap, drop or add a card, logo, real page or animated diagram at the moment you name. It
  re-plans, makes stills of just those moments, checks them, re-renders only the frames that
  changed and opens the next round on the review page. New: `plan.py cards` (each card and the beat
  it came from), `plan.py beat` (change, drop or add one beat by card, time or word),
  `edit.py stills --at` (stills of chosen moments), `edit.py patch` (re-render what changed since
  the last render and splice it in; `render.plan.json` records the plan each render came from).
  `template-filler` fills `flow` diagrams; `stills-critic` adds a blind read of each card.
  Tests: `plan.py demo`, `edit.py demo`, `sheet.py demo`, eval `move-card-off-caption`.
- Fixes from the first real run of `overlays`:
  - A vertical full-frame scene (a `flow` diagram, a scene capture) drew out to 94% of the width,
    under the app's like and comment buttons. The scene box is now x 14-86%, y 14-66%
    (`Scene.tsx`, `plan.py`), and a diagram in it still draws on the scene's own ground.
  - A logo within 0.5 s of a scene was dropped without a word. plan.py now warns and says to end the
    scene sooner.
- A `flow` diagram is now an overlay in the band beside or above the head on vertical too, so the
  speaker stays on screen. It was a full-frame white board. A full-frame scene comes only from a beat
  with `"layout": "scene"`, and `check.py plan` FAILs a scene no beat asked for. Tests: `plan.py demo`,
  `check.py demo`.
- In a scene the user asked for, captions that the board already shows fade out and back in over
  0.24 s. They vanished in one frame (`check.py render`: "the picture jumps in one frame").
  Test: `tests/test_record.mjs` (`captionFade`).
- Sound cues start on the frame the renderer plays them. A cue between frames played up to half a
  frame early, so the cue check missed most of a short pop ("pop cue -28 dB: not heard"). Test:
  `plan.py demo`.
- Out of the box, captions are plain white TikTok Sans: weight 600, 4.2% of the frame's long side (was
  5.5% at 800), case as spoken, no stroke, box, shadow, highlight or pop. It is the default with no
  creator and a new `plain` captions answer (`profile.py` `PLAIN_CAPTIONS`); a creator's measured
  captions and your taste still win. Where the footage is too bright, a page gets a soft shadow, then a
  feathered glow, and a stroke or backing only where it would read under 3.3:1. `check.py` warns on a
  caption or look font Google Fonts does not have (the render would draw Inter), and a font that fails
  to load now stops the render with its name. Tests: `profile.py demo`, `plan.py demo`, `check.py demo`.
- The review page is redesigned (direction B): a light stone page with a stage switch and a quiet
  status line; on the cut, the transcript beside the video with cut words and pauses struck and the
  line playing now highlighted; notes as bubbles with the frame, time and words, Claude's answers
  and its work steps under them; a composer whose clock follows the playhead; a timeline split at
  cut points or chapters with numbered note pins, and Cards / Zooms / Captions tracks on the edit;
  Compare plays two rounds side by side; Stop while Claude works; a bottom sheet on phones.
  `review.py` writes `review/data-<stage><round>.json` for it. Test: `review.py demo`.
- Notes keep working while Claude works on a round: they are queued for the next round and open on
  it when it lands, moved to where their words are said on the new cut, with a new frame still.
  `wait` never returns on them; Stop puts them back into the reopened round. The note's time is
  always the playhead, read at save: scrubbing, a transcript word, a pin or a key moves it, typing
  or not (the click-to-hold on the clock is gone). Test: `review.py demo`.
- The review page has a dark mode. It follows the system setting until you pick light or dark with
  the switch in the header, and remembers the pick in that browser.
- Review notes can be edited in place while they are unsent or queued for the next round: the text
  (click it, Enter saves, Esc cancels), the moment (move to playhead: new frame still and words), which
  versions it is for, and its images. Once Claude has the round they are read-only. Test: `review.py demo`.

## ai-editor 2.2.0 (2026-10-09)

- Review-page notes now reach your taste. After send or approve, Claude picks the notes that are
  preferences, asks the scope once for the round, and runs `review.py learn`, which saves them with
  `taste.py add` and marks the rest one-off. Each note in review.json records what happened to it
  (`taste`: rule id, `video-only`, `suggested`, `one-off`). `wait` ends with the command, `round`
  lists notes not learned yet, and `taste.py report` marks rules that came from review notes.
  `improve.py collect` reads every `*/review.json` under edits, clips and product: notes marked
  would-help-everyone and rules repeated across videos. Tests: `review.py demo`, `improve.py demo`.
- Each review round keeps its own copy of its video in `<edit>/review/` (`v-cut1.mp4`,
  `v-edit2-wide.mp4`), so a new render to the same `cut.mp4` no longer changes what an earlier
  round's tab replays. Test: `review.py demo`.
- After an approve, the review page footer says the round is approved, not "Claude is working on
  your notes". Test: `review.py demo` (runs the page's `listenText` in node).
- Fixes from a real-footage test of this release:
  - `learn.py` measures your pauses from the audio of both files (build_timeline.py's threshold and
    silencedetect), at every join, not from word gaps. Whisper stretches word ends over pauses, so a
    205 s take measured 6 pauses and saved `cut.max_pause` 0.08; it now measures 18 joins, median
    0.17 s, and saves 0.26. Re-learning the same value saves nothing. Test: `learn.py demo`.
  - A `build_timeline.py --dry-run` no longer counts your taste rules as applied, so the next
    correction is not reported as a regression. Test: `taste.py demo`.
  - `join.py` output was 21 ms out of sync (audio late). Parts now keep PCM audio and the joined
    file encodes it once. `check()` fails a file whose streams start over half a frame apart.
    `parts.json` adds each part's audio length and full path. Test: `join.py demo`.
  - `links.py` reads macOS Terminal drag-and-drop paths (`My\ Takes/IMG\ 0001.MOV`), says when a
    local file is not there, and keeps several files in the order you gave them. Test: `links.py demo`.
  - The skills define `$PY` and `$VPY` as the run.py path (`python3 "$PY" ...`), so the commands
    work in zsh, the macOS default.
  - `judge_cut.py apply` dropped every finding that quoted a join (`he ended up <<7>> he ended up`)
    as "quote is not in the paper edit": the paper lost its `<<n>>` markers before matching and the
    quote kept them. Both now drop them. The judge's paper edit labels its lengths as words only, and
    adds the last build's real lengths and its CLIPPED line from `paper-edit.md`. Test: `judge_cut.py demo`.
  - A stretched word label that starts on the previous word's tail is fitted after the silence
    inside it. The real take's "if" (labelled 192.75-193.41 s, said at 193.30 s) was fitted onto
    "you", fell in a pause cut and showed as CLIPPED at any `--pad`. Test: `test_build_timeline.py`.
  - `verify_cut.py` no longer prints a SURVIVED span that would cut words of a kept line. It says a
    word label is off instead. On the real take it had offered a span that cut "better. if you".
    Test: `verify_cut.py demo`.
  - A kept span under 0.2 s at the head of the take is dropped. `decisions.json` had started with a
    one-frame flash (0.0-0.033 s) and a jump to 0.43 s. Test: `test_build_timeline.py`.
  - `read_cut.py chunks` writes no prompt for a chunk with no kept line (a long cut block) and says
    which it skipped. Each reader now sees the cut blocks between sentences in its chunk; before,
    only lines with a time reached a reader. A verifier sees only the lines around its finding, in
    order, not every cut block in the take. `verify` names any reader-N.json that is missing, and
    `-h` prints the help. Test: `read_cut.py demo`.
  - The default style (no creator) pushes its zooms over 0.8 s instead of a 0.0 s punch, so the
    recommended path passes the editor's own smoothness check. Test: `profile.py demo`.
  - The render check measures each zoom against the cut behind it, so a handheld camera's own
    movement no longer reads as a surge (16 of 16 zooms WARNed on the test take; now 0). It never
    advises the zoom kind already in use. Test: `quality.py demo`.
  - The render check no longer counts white text in the footage under a caption as a second caption
    line, and reads a card's first frame against the footage a frame either side, so a card fading
    in is not called a first-frame flash. Tests: `quality.py demo`.
  - `route.py` no longer takes capitalised common words ("This", "Can", "So") for names when the
    transcript has no full stop before them. Test: `route.py demo`.
  - `plan.py` prints its caption contrast fixes as one line with a count and the three lowest pages,
    not one line a page. Test: `plan.py demo`.
  - A laptop render that prints no new frame for 3 min (or 200 frames' time) is stopped and rendered
    again in 200-frame pieces, then joined. A failed render prints one short message with the log
    path and the next step instead of a traceback. `render.mjs` prints `Rendered N/M`. Test: `edit.py demo`.
  - `edit.py estimate` says when its laptop speed comes from another video, as a rough guess.
  - `chapters.py` writes nothing on a FAIL and removes an old `description.txt` when run without
    `--intro`. Chapter titles are picked from `captions.txt`. Test: `chapters.py demo`.
  - The default zoom spacing reads the same in start and style-edit: a move at least every 5 s.
  - A `matte.py` WARNING names the field that moves the card: the beat's `box`. Test: `matte.py demo`.
  - `profile.py defaults` saves the style defaults when the user says "use the defaults", so
    `missing --style` stops listing all ten after setup. Test: `profile.py demo`.
  - A local file's route action says it is cut where it is, never copied. Test: `links.py demo`.
  - `retakes.py remap` follows a beat to the same word said again in its sentence instead of
    dropping it. Test: `test_retakes.py`.
  - `plan.py` uses the source's real frame rate (29.97 stays 29.97), so the plan has the cut's 1996
    frames, not 1997. Test: `plan.py demo`.
- Several takes of one video. When the user hands over two or more files, the editor asks in the
  question box whether they are one video (in the order the user gave them) or separate videos.
  For one video, `cut/scripts/join.py` joins them into `edits/<name>/joined.mp4` before transcription,
  then the normal cut runs. Each clip is fitted to the first clip's size (rotation applied, black bars,
  no stretching), one frame rate and 48 kHz audio, so upright, sideways and variable frame rate phone
  clips join cleanly. It exits 1 when any clip or the joined file has audio and video more than 0.1 s
  apart. `links.py route` asks the question as one `ask` item (kind `takes`). Details:
  `cut/references/takes.md`. Tests: `join.py demo` (in demos.sh), `links.py demo`.
- The editor can learn how you cut from a video you already edited by hand. Give it the raw take and
  the version you posted (setup asks once, and start offers it when you say you edit by hand). The
  taste skill's `learn.py` transcribes both, lines the words up and measures the pauses you leave,
  the pauses you tighten, which take of a repeated line you keep, and the fillers you keep. It saves
  what it measured often enough as your taste, with the counts in each rule: `cut.max_pause`, the new
  `cut.keep_fillers` (retakes.py then proposes no filler cuts) and word rules for retakes. It also
  lists the false cuts: words you kept that the default cut would remove. Test: `learn.py demo`,
  `test_retakes.py`.
- The read-through before a render is scored, not eyeballed. The new `cut-judge` agent grades the
  paper edit against `cut/references/judge-rubric.md` (six checks: a mistake left in, a broken join,
  a good take destroyed, a lost setup, a weak reason, an under-cut) and returns findings as JSON.
  `judge_cut.py apply` turns them into `spans.json` edits by quote, never by timestamp, and the agent
  loops until nothing is left to apply (3 rounds at most). A restored line is frozen so rounds cannot
  argue. Takes over 5 minutes first get parallel readers (`read_cut.py`, one `cut-reader` agent per
  ~180 s, then one verifier per proposed cut that argues to keep it): they catch a line re-said in
  new words and a sentence stitched from two takes, which word matching misses. After approval,
  `judge_cut.py score` records which judge changes the user reverted in
  `$AI_EDITOR_HOME/judge-eval.jsonl`; below 60% precision over 5+ changes, `apply` only suggests.
  clip-editor grades each clip the same way. Tests: `judge_cut.py demo`, `read_cut.py demo`.
- A whole edit no longer waits for the cut's approval to start the visuals. When start runs the cut,
  the new `visual-prep` agent starts in the background as the cut page opens: images, captions,
  beats, visuals.json, captures and the face pass, on the first cut. It plans, renders and uploads
  nothing, and the cut page stays the only thing handed over. A cut-first request made to the cut
  skill alone starts nothing. Every prepared visual names a word and which time it is said, so a
  re-cut after notes needs one command: `retakes.py remap` re-points each one to the new cut and
  drops those whose word was cut. Test: `test_retakes.py`.
- A join could cut into a word whose transcript time was wrong (numbers worst: a word that started
  0.6 s before its label lost its first syllable to the lead-in cut). `build_timeline.py` now reads the
  audio at every join and moves any that lands inside speech out to the nearest quiet frame, at most
  0.6 s and never into a word the cut removes. It prints how many it moved and lists any it could not
  fix (`splices_in_speech` in report.json). Skipped under a music bed, where word labels bound the
  joins. Tests: `test_media.py` (a tone burst with a late label), `test_build_timeline.py`.
- A keeper that starts with a stumble ("now, now one thing") passed every check. `verify_cut.py` now
  lists each word or two-word pair said twice in a row in the render as `DOUBLED`, with its time and
  the span that cuts the first one. Claude keeps the natural ones. Test: `verify_cut.py demo`.

- YouTube chapters from the final cut. For a 16:9 video, style-edit step 9 offers chapters next to
  the export. Claude picks the titles from the transcript; `chapters.py` times each one off
  `cut.transcript.json` and checks YouTube's rules: first at 0:00, at least 3, each at least 10 s,
  in order. Writes `edits/<name>/chapters.txt`, and `description.txt` with `--intro`. Test:
  `chapters.py demo` (in demos.sh).
- Hook check. When the user gave a title, `cut/scripts/hook_check.py` finds the second its key words
  are first said in the cut and prints the first 10 s, so Claude can say when the opening misses the
  promise. Cut step 6 runs it after approval. Test: `hook_check.py demo` (in demos.sh).
- `check.py render` now checks motion on every frame of the whole picture, not only on each card. It
  FAILs a one-frame flash (frame 0 too) and one or two black frames while the footage has picture, and
  WARNs a one-frame jump that no cut, zoom or card change explains. Each names the time and the fix. A
  fault the footage itself has is skipped. Test: `quality.py demo` (a clean clip passes; a white flash,
  black frames and a jump are caught).
- Every render now opens on a review page in the browser instead of a file path in the chat: the
  cut, the styled edit, each clip and a product video. Play, scrub and leave a note at a moment (the
  frame is saved, images can be pasted on), send the notes, and Claude fixes and renders the next
  round on the same page, with its progress shown live. Approve moves on. Earlier rounds stay as
  tabs; several videos in a round (every clip of a long video) are tabs you can compare side by
  side. Notes save in `edits/<name>/review.json`. Stdlib only, Mac, Windows and Linux, the default
  browser, 127.0.0.1 with a random token. The live preview before the render is unchanged.
  `lib/ai_editor/review.py`, `style-edit/references/review.md`. Test: `review.py demo` (in demos.sh).

- The Modal hedge tested on a real render. 45 s of the sample take (1,352 frames, 9 pieces, 3
  containers) with piece 0 held in its container (`AI_EDITOR_MODAL_SLOW_PIECE=0:600`, test only, off by
  default): a second copy started, finished first, and the held one was cancelled. 197 s against 189 s
  with nothing held; $0.032 on the bill against $0.037. `check.py render` 0 FAIL. The render's saved
  start-up read 124 s, because the second copy's container boots late on purpose. Start-up now counts
  only first copies. Test: `modal_render.py demo`.
- The Modal estimate counted the whole footage upload when Modal already held it (a re-render uploads
  in 3-4 s). It now asks Modal by each file's hash and counts only what is missing, without sending
  anything (about 1 s; every byte when Modal is not set up or does not answer). Test: `edit.py demo`.

## ai-editor 2.1.0, creator-teardown 2.4.0 (2026-10-08)

- Setup times are now measured, not guessed. Six clean GitHub runs of the e2e job (2026-10-08) took
  25-36 s to install from zero on Linux, 33-49 s on a Mac, 66-75 s on Windows (packages 11-33 s,
  renderer with Chrome 8-33 s), with the tiny test model. README and the setup skill quote these.
  `tests/fresh_install.py` ends with a table of each step's time, also in the job summary on CI.
  Test: `fresh_install.py demo` (in demos.sh).

- A beginner who left the names question blank got no logos or captures: `route.py beats` marked only the
  profile's `names`. It now also marks any word written with a capital inside a sentence and says which ones
  are not in the profile. The sample take's beats list Jev, Claude, Haiku, Opus and Fable. Test: `route.py demo`.

- Output a new user could not read. face.py and `check.py render` no longer print OpenCV's "Targets are not
  supported by the new graph engine" WARN (its log is set to errors where the detector is made).
  `check.py render` no longer prints seven ffmpeg "Broken pipe" lines after its summary (a frame reader that
  stops early stops ffmpeg first). The flow scene tweened a veil it never draws on a scene's ground: 15 "GSAP
  target undefined not found" lines on the sample's stills, now 0. Setup keeps npm's "added 369 packages" and
  "Has browser at ..." back unless the step fails, and a model download names the file, not its pinned URL.
  `transcribe.py` prints one line for its re-heard words, `profile.py style` says "the default style (smooth
  zooms about every 6 s, 3-word captions)", and the sound kit prints one line, "4-5 dB under your voice".
  Tests: `face.py demo`, `check.py demo`, `setup.py demo`, `models.py`, `test_media.py`, `sfx.py demo` (now in
  demos.sh), smoke.py (stills fail on any GSAP target warning).

- `verify_cut.py` SURVIVED lines gave no time, so a doubled "and, and" went on into captions. Each line now
  prints its cut time, its source time and the spans.json entry to add (`after` set). Test: `verify_cut.py
  demo` (in demos.sh).

- Intake wording disagreed with itself. One id list everywhere: `audience` and `names` per video (the
  audience answer also saves `goal`), the style questions in three calls that start, setup step 8 and
  intake.md share. With no creator the caption option reads "clean, 3 words at a time". `profile.py set`
  given a bare `key value` among `key=value` pairs names the argument that is wrong. Test: `profile.py demo`.

- Render estimates. The laptop benchmark times Chrome's start-up apart from the frames (it was folded into
  the per-frame speed); on the 44.9 s sample cut the estimate was within 25% of the render in 3 of 4 tries.
  The GitHub Actions and Lambda lines say "Not set up yet" the way Modal's does. README and cloud.md carry
  one set of numbers, each named by what was rendered: the 44.9 s cut on Modal 2.7 min on 3 machines, about
  $0.03; the uncut 3.4-minute take $0.18-0.19 on the bill; $0.06 for 60 s and $0.54 for 10 min (estimates).
  Test: `edit.py demo`.

- Stale docs. motion.md and contracts.md: a hard-cut scene starts `CARD_LEAD_S` before its word.
  teardown-page.md: slow-drifting footage goes to `drift_dets`, with what it misses. plan.md: how the matte
  `--modal` cost is worked out. render-watcher covers Modal. contracts.md: `flow` is a full-frame scene on
  vertical and a box on wide, as plan.py does it.

- Link routing. A Drive link carries its share how-to only for a failed download, and its edit folder is
  named after the file. Podcast analytics redirects (podtrac, chartable, podsights, op3 and others) are
  stripped to the host's own file. An Instagram reel yt-dlp cannot open comes back with a note saying so.
  Test: `links.py demo`.

- style-edit shapes.md opens with a whole two-beat visuals.json, so the file's shape (one JSON array of
  beats) is shown before the per-pick table.

- A vertical capture too small to read became a sticker of the page's own headline, which the speaker never
  said, with its tight lines touching. plan.py now cuts a capture to a sticker only around words marked on
  the page (`find` or `highlight`). With none marked, or marked words set tighter than the captions' line
  height (1.14), it drops the card and says why and what to add (a sticker beat with a `find`, which
  capture.mjs re-sets with open lines). The message for a cut says plan.py did it. Test: `check.py demo`
  (the sample's two unmarked captures drop; the marked headline set 150 px apart on 212 px lines drops; an
  open line becomes a sticker).

- The default render WARNed a one-frame zoom snap and a jittering logo, with fixes the model could not act
  on ("render with the current StyleEdit.tsx"). plan.py moves a zoom change out of a card's entrance so the
  punch finishes before the card starts, or, for a full-frame scene, to the scene's middle where it is
  hidden; two zooms closer than a punch's 0.16 s travel join into one. `quality.py` skips zoom moves under a
  scene, reads one just before a scene only up to its start, and now catches a zoom that drops out and
  straight back in one frame. Its jitter check needs 2+ frames of movement each side of a turn, so a thin
  logo edge flickering through a fade no longer counts. The logo sting lost its ring, which popped in on one
  frame. Zoom, jitter and cover WARNs now name a style.json, visuals.json or plan.json change. The sample's
  default render: 0 FAIL, only the loudness WARN. Tests: `plan.py demo` (the 28.05 s punch before a scene),
  `quality.py demo` (the out-and-back snap; the logo's one-frame flicker).

- Someone else's short video recommended editing it as your own. A public TikTok or YouTube Short pasted
  without `--own` now asks with **Copy this creator's style** first; **Edit it as my video** is second.
  Every `ask` item from `links.py route` carries its `question`, which start/SKILL.md says word for word.
  Test: `links.py demo` (a 136 s TikTok and a 39 s Short put `creator` first; every ask has a question).

- "Finish setup" after the one-command install found nothing to finish. `setup.py todo` now lists every
  optional step not done yet (the three keys, the style questions, Modal, the matte), from the same checks
  doctor reads, whether or not it was saved for later. `setup.py later <step>` refuses an unknown step with
  exit 2 and the list of steps. setup/SKILL.md no longer asks for times doctor does not print. Test:
  `setup.py demo`.

- Audio-only podcast clips held still: only the captions moved, and `check.py render` WARNed "nothing moves"
  for the whole clip. The renderer now draws the cover itself (plan `cover`, from `clip.json`): a slow push
  on the sharp cover to 1.12x and the blurred ground easing back from 1.06x and drifting down, both on one
  `sine.inOut` over the clip in log space, plus a 1.02x `punch` on each sentence start (motion.ts
  `punchAt`). No zooms on those clips. The cover is 640 px at y 320 so the push stays inside the 9:16 safe
  frame. `quality.py` counts the cover as moving where its edge travels 0.5 px/s or more, and measures the
  push on the render (WARN when under half the plan). Tests: `tests/smoke.py` renders a 16 s audio clip and
  fails on a "nothing moves" WARN (it did before this change); `plan.py`, `quality.py`, `clips.py` demos.
  Live on a public feed episode, a 25 s clip: render 35 s, check render 0 FAIL 0 WARN, push planned 0.113,
  measured 0.113 log-scale.

- An audio-only podcast stopped at clips: a feed or Spotify episode downloads `source.mp3`, and
  `clips.py` looked only for `source.mp4/mov/mkv/webm`. One `source()` lookup now finds video or audio
  (mp3, m4a, aac, wav, ogg, flac, opus) for candidates, page and trim; `link` keeps an audio file's
  extension. `links.py` reads each episode's artwork from the feed (the episode's itunes:image, else the
  show's) into the episode options, and `fetch --direct --cover <image>` (or a Spotify link) saves it as
  `cover.jpg` next to the audio. `trim` makes each audio clip a 1080x1920 video: the cover blurred and
  dimmed to 30% fills the frame, the sharp cover sits above the captions (no artwork: the file's
  embedded art, else black); `clip.json` says `audio_only` and `profile.py style` keeps captions on for
  it. The picks page plays audio previews. Tests: `clips.py demo`, `links.py demo`, `profile.py demo`,
  and `tests/smoke.py` renders a synthetic audio clip through the real renderer with `check.py render`
  0 FAIL. Live on a public 4-minute news feed episode: episode list 0.2 s, download with cover 1.5 s,
  Whisper 32 s, candidates 0.4 s, picks page 1.5 s, trim 5 s, render 14 s, check render 0 FAIL.

- A podcast feed link (RSS or Atom, 442 episodes) went straight to clips with no episode picked, and
  yt-dlp `--no-playlist` was still walking the feed after 5 minutes. `links.py route` now reads the feed
  itself (stdlib, 15 s timeout, 32 MB cap; an Apple Podcasts show page through the iTunes lookup API)
  and returns an `ask` with the newest 10 episodes (title, date, length, audio url), the newest 3 as
  options, newest first. `fetch --direct` downloads only the picked file, no yt-dlp; a feed passed to
  `fetch` says to pick an episode. Every yt-dlp call on a link that can be a playlist (`probe`, `fetch`,
  product-video's music step) adds `--playlist-items 1` and a hard timeout (60 s to read, 30 min to
  download) that ends in a sentence saying what to paste instead. clips/SKILL.md says what a podcast
  link does. Measured on one public feed: episode list in 0.65 s, download started 1.7 s later.

- `check.py render` FAILed a behind card the cutout already covers ("drawn over the face ... up to 41%
  of the head", fix: face.py, plan again, which loops). It looked the matte up by its 4-a-second
  sample number instead of the plan's frame, so no matte was found, and ffmpeg's fps filter handed
  it the render 0.1 s off the footage it compared with (mid zoom-out at 3.5 s). It now samples exact
  frames and reads the matte the render drew at that frame; a behind card counts as on the face only
  where it shows on the speaker's solid matte. A behind card with no matte there says to run matte.py.
  On the sample take: 3 face FAILs -> none. Test: `check.py demo`.
- A re-plan dropped the cutouts, and matte.py re-cut a whole range when a card moved (195 frames,
  49.5 s, for 30 new ones). Matte frames are now named by their frame of the cut, in one folder per
  cut and output size, and only frames not cut yet are cut; plan.py keeps every cutout whose frames
  are all there. On the sample take, a re-plan with the same ranges needs no matte run, and one that
  moves a card cuts 30 frames in 10 s; the cutout folder is 179 MB, was 278 MB. matte.py `--estimate`
  prints the frames, time and cost and stops. style-edit step 4 runs matte after music's re-plan and
  says to run it after any later plan. `check.py plan` and plan.py print the real edit path (was a
  literal `edits/<name>`). Plans made before this need plan.py and matte.py again before a render.
  Tests: `matte.py demo`, `check.py demo`.

- A caption correction into several words ("use." heard, the cut says "are using.") was one token,
  which plan.py's word cleaning glued into "areusing" on stills and the render, and `check.py render`
  flagged as a LOOK. `retakes.py caption_words` and `retakes.py fix` on captions.json now write one
  token per word, the original word's time shared by letter count. Clip edits run the same captions
  step. Test: `test_retakes.py` (one heard word corrected into two gives two non-overlapping tokens).
- A scene cut in hard (`cut`) started SCENE_LEAD_S (0.3 s x k) before its word, a lead sized for a
  transition that grows, so the picture changed up to 0.4 s early. It now starts where a box card
  does, CARD_LEAD_S before its word; match, iris and the other growing transitions keep the lead.
  `quality.py` counts a cut scene as landed on its first frame. Tests: `plan.py demo`, `quality.py demo`.
- Teardowns made before `"transitions"` was written left the key out, so a creator who only cuts
  still got match / iris. `profile.fill_transitions` (run by plan.py on load) now derives them from the
  style's measured `pace.cut_kinds`, the same rule as visual.py; a style with no cut kinds keeps the
  default and plan.py says re-running the teardown gets the creator's transitions. Test: `profile.py demo`.

- The code kind guess called white one- and two-line titles over photos "photo" or "UI recording".
  `text_fill` is now the share of the box all its OCR lines cover (it was the biggest line), and one
  to three lines covering half the box or more is a text card before the moving test (the picture
  between the letters can move). On the hand-labelled titles of two public slow-drift videos: 6/16
  -> 16/16 and 2/4 -> 4/4 text card (the documentary with look.py's caption marks cleared; with
  them, 2/16 both ways, see Next). Test: `graphics.py demo` (a two-line title over a moving photo).
- `laid_on` dropped titles that arrive and leave on cuts. A drift track is now also kept when it
  starts or ends on a cut (from visual.json or a frame-wide jump) with one to three OCR lines
  inside, or when a hard cut inside its run changes the picture between its letters but not the
  letters. Test: `graphics.py demo` (generated stills, a title held across a cut with no OCR, a
  title from one cut to the next with OCR). Measured: documentary precision / recall 0.00 / 0.00
  before and after; generated stills 0.00 / 0.00 -> 0.05 / 0.25 (the title that lands on a cut is
  found). What still misses them is in Next.

- Modal renders took 5.2 min on the 3.4-minute sample take where the estimate said 2.9 min. Measured
  causes: the upload sent the bundle as ~3,700 small files, one request each (44 s, 40 s even when
  nothing had changed); one container in each render ran its piece 2-10x slower than the rest (213 s
  against a 107 s average; another time 368 s against 16-61 s); the pieces downloaded one after
  another after the last finished (39 s). Containers started 4-18 s after submit, not 225 s: that
  figure had the download and join counted as start-up.
- Fixes: the code goes up as one tar with fixed file times, so Modal skips it by hash when unchanged
  (upload 44 s -> 22 s new, 3-4 s repeat). Each container takes three pieces from a shared queue, and
  once the queue is empty a piece still running at twice the median gets a second copy on another
  container; the first to finish counts. Pieces download as they finish. Containers: as many as keep
  the 23 s billed boot under 20% of each one's bill (17 for the sample take).
- The estimate now adds upload, start, the work over the containers times a straggle factor, and the
  tail (last download and the join), each measured on the last render and saved to `modal.json`;
  before the first render, the sample take's (`edit.py` `MODAL_MEASURED`). Sample take after: 184 s
  (estimate 3.1 min) and 257 s on a laptop at load average 131 (122 s of the join under that load),
  $0.18-0.19 on the bill as before. Tests: `edit.py demo` (container count, pieces, the estimate
  from given speeds), `modal_render.py demo` (the tar is identical across file times, the measured
  speeds, a stuck piece replaced and cancelled).

- Modal render tested live on the 3.4-minute sample take (6,167 frames). It failed on every container:
  render.mjs asked for one tab per core Node reports, and Remotion caps at `nproc` (4 on a Modal
  container). render.mjs now takes Remotion's own ceiling. Test: `modal_render.py demo <bundle> <plan>
  <out>` with a fake `nproc` of 4.
- A failed Modal render left the job's folder on the Volume: a container still running wrote it back
  after the delete. The delete now waits until the app has stopped. Test: the same demo.
- Modal billed each container 60 s idle after its piece. `scaledown_window=2` cuts that.
- The printed Modal cost was 28% under the bill ($0.131 against $0.181). Chrome uses about 4.6 of the
  4 cores requested and each container is billed about 23 s past its piece; the cost now counts both.
  First-render guesses moved to the measured 0.29 s a frame and 70 s of start-up. Test: `edit.py demo`.
- Captions with no font named rendered in system-ui: SF Pro on a Mac, another font on Modal, GitHub
  Actions and Lambda, so the render did not match the approved stills. They now load Inter, as does any
  font Google Fonts does not have. Test: `tests/check_plugins.py`.
- Measured: image build about 2 min once (NodeSource's signed apt source works), render 6.5 min,
  $0.18 on the bill, `check.py render` 0 FAIL, the Volume empty afterwards.

- Teardown graphics found nothing over footage that only drifts (slow pushes on stills, dissolves
  between them). New in overlay mode: `drift_dets` keeps hard edges that hold exactly still for
  +-1 s while the picture's other edges move, and drops a box whose surround holds still too (the
  fixed point of a push). A drift track is grown on its own lettering (`grow_drift`), snapped to the
  OCR lines it holds (`to_text`), and kept only when its box changes at its entrance or exit while
  the rest of the frame does not (`laid_on`). Samples in a dissolve or on a cut find nothing.
  Faces that turn up all over the frame (portraits in a documentary) no longer count as a speaker,
  so such a video gets overlay mode. Test: `graphics.py demo` (a title over a slow push, a hard cut
  with nothing on it).
- look.py marked held titles as captions when there was no transcript: OCR misreads of a held line
  restarted its run, so the 4 s limit never fired, and the caption band then hid the titles from
  graphics.py. A line now carries on a nearly identical one from the sample before. Test:
  `look.py demo`.
- Re-scored on one public documentary (colourised stills, slow pushes, dissolves, 8 hand-labelled
  one- and two-line titles; 90 s): precision 0.00 / recall 0.00 before, 1.00 / 1.00 after. OCR read a
  line inside every title; 3 of 8 were marked captions before (and set the caption band), 0 after.
  The code kind guess still calls most of these titles "photo".

## ai-editor 2.0.0, creator-teardown 2.3.0 (2026-10-07)

- Teardown graphics in overlay mode (moving footage, no steady speaker) had no entrance or exit.
  `overlay_motion` tracks the graphic's settled picture through the source frames (where it is found
  gives a slide, its size a scale, how much of it shows a cut or fade) and fits the curve with the same
  `fit_ease` as plate mode. A fit under 1.5 frames now reads as a cut in both modes. Test:
  `graphics.py demo` (card slides up 0.3 s power3.out, tile cuts in and fades out over moving footage).
- The code-only kind guess called a one-line word mark in a near-square box a logo. A box whose biggest
  OCR line covers half of it or more (`text_fill`) is a text card. Test: `graphics.py demo`.
- Checked on one public non-talking-head explainer (8 hand-labelled graphics): overlay mode precision
  0.00, recall 0.00 before and after; the miss is detection on near-still footage (now in Next).

- The Modal render image installs Node from NodeSource's signed apt source; check_plugins now rejects any downloaded script piped into a shell, root or not.

- The Debian and Ubuntu Node fix line ran NodeSource's setup script as root. It now adds NodeSource's
  signing key and apt source by hand, then installs `nodejs`. `tests/check_plugins.py` fails any file that
  pipes a downloaded script into `sudo` and a shell. Test: `setup.py demo`.
- A Flatpak Chrome, Chromium or Edge left login.mjs saying "no Chrome found". It runs only inside its
  sandbox, so it is still not launched, but login.mjs and doctor now name it and give the fix (a snap,
  distro or Google Chrome install). Doctor has an optional `chrome` row from the new `login.mjs browser`.
  Test: `node tests/test_record.mjs` (chrome lookup), `setup.py demo`.
- clips told Windows users to copy the source video, often several GB. `clips.py link` makes
  `source.mp4` a hard link on the same drive (no admin needed), else a symlink, else a copy, and the
  skill uses it on every OS. Test: `clips.py demo`.
- The renderer copy in `~/.ai-video-editor/remotion/src` kept components deleted from the plugin:
  edit.py copied over it with `dirs_exist_ok`. `mirror()` now removes files and folders gone from the
  plugin's `remotion/src`, inside that folder only. Test: `edit.py demo`.
- product-video's brief asked 11 questions over three calls. It now asks the four that change what gets
  built, then one question confirming the defaults for the rest (style, length, login, music, sound,
  voice), with "Change some" asking only the ones named.
- cut's step 0 told Claude to ask "cut first or everything" even after "edit my video like @creator",
  a request that routes to start, which decides that itself. The line now says so.
  `tests/check_plugins.py` fails a skill that quotes another skill's trigger without naming that skill.
- cut, clips, product-video and improve ran `python3` scripts with no line saying `py` on Windows; each
  now has the line the other skills use. `tests/check_plugins.py` fails a skill that runs a
  `python3 "<script>"` command without one.
- A suggestion sent as a public GitHub issue kept the names, domains and creator handles from the user's
  profile, and any bare domain (`acme.io`): `taste.py scrub` only caught full URLs, emails, @handles,
  paths and media files. Every `names` entry (name and domain) and every creator handle in profile.json
  now becomes `<name>`, and any other bare domain `<domain>`. File names like `plan.json` stay. Test:
  `taste.py demo`.
- `setup.py setkey gemini` sent whatever token-shaped text was on the clipboard to Google to test it.
  `keys.verify` now refuses a Gemini key that does not start with `AIza` before any request, and says a
  Gemini key was expected. TypeSafe and ElevenLabs have no documented fixed prefix, so they are not
  checked. Test: `keys.py`.
- Blending creators dropped the pace creator's scene transitions: `profile.py` PARTS["pace"] did not list
  `transitions`, so the blend fell back to style-edit's default. It now comes with pace, as in
  creator-teardown's editplan. Test: `profile.py demo`.
- A creator measured with no drop shadow lost the contrast treatment on bright footage: Captions.tsx read
  `shadow: false` as "a scene is up" and dropped the treatment with the shadow. Scenes now set their own
  `flat` flag; `shadow: false` only drops the default shadow. Before: the no-shadow bright-desk render read
  1.24:1 and `check.py render` FAILed; after, it passes. Test: `tests/smoke.py` (the `noshadow` contrast case).
- A creator who only cuts got match in / iris out on every scene. Scene.tsx has a `cut` transition (no
  transition either side), creator-teardown writes `"transitions": []` when the cuts it measured are all
  hard, and plan.py turns that into `cut` in and out (no list still gives match / iris). The
  `same-transition` tell no longer fires on all-cut scenes, which is its own fix. Test: `plan.py demo`,
  `visual.py demo`, `ai_tells.py demo`, `node tests/test_record.mjs` (cutPhase).
- ai-tells.md named a real person for a caption preset; it now says "the uppercase yellow-keyword stroked
  caption preset" and keeps the source link.
- product-video loaded the home page twice: once for the brief (`--pages 0`) and again in the full crawl.
  The full crawl now starts in the background before the brief; crawl.mjs writes site.json as soon as the
  home page is shot (`pages_pending`) and again with the inner pages, `product.py copy` waits for the
  first and `product.py pages` for the second. On linear.app: 55 s + 56 s of crawl before, 54 s after
  (the inner pages finished inside the home page's time). Test: `product.py demo` (wait_site).

- creator-teardown did not measure how a caption's words change as they are said (`highlight None` on a
  grey-to-dark karaoke). look.py now reads every source frame inside the caption box of up to 8 captions a
  video, times each word from the transcript, and names the style from what a word looks like before it is
  said: `reveal`, `karaoke`, `highlight`, `pill`, `none`, with how far the change lands from the word. It
  writes `captions.effect` in style-edit's names (karaoke + `inactive_opacity`, reveal, word_highlight for a
  box behind the word; a said word that only changes colour keeps the entrance and its `highlight_color`)
  and `captions.shadow`. A moving yellow word used to become `word_highlight`, which style-edit draws as a
  box. A highlight colour that never follows the words is now `emphasis_color`: on a real talking-head
  creator (5 videos, frames checked) the old style.json would have turned every said word yellow; the
  frames show whole captions with one static yellow keyword. Test: `look.py demo` (five fixture clips, one
  per style, the timing within 0.1 s).
- App icons were labelled "text card". A small, near-square graphic of 8 colours or fewer with a line of
  text at most (none running out of it) is now a logo in the code's guess, and the Gemini kinds pass gets
  each crop's size and shape on screen. A real red title banner stays a text card. Test: `graphics.py demo`,
  `gemini.py demo`.
- On creators with no steady speaker or plate (vlogs, walks, b-roll) the graphics detector called the
  moving footage a graphic and missed the real ones. graphics.py now switches to an overlay mode there: what
  holds still while the footage moves, rectangular and not flat, with text or a hard edge. Hand-labelled
  fixture (3 graphics, a still sky and a moving ball over a panning 3-shot clip): precision / recall 0.00 /
  0.00 before, 1.00 / 1.00 after. Test: `graphics.py demo`.
- The AI-tell scan raised a font BAN ("Inter") from Gemini's closest-font guess on one look. Gemini now
  rates its confidence; a font tell stays a BAN only when 3+ videos agree (75%) and most rate it high,
  otherwise it is a WARN worded as a guess with the vote count, and look.md marks the font as a guess. Test:
  `report.py demo`, `gemini.py demo`, `look.py demo`.
- The teardown wrote no top-level `transitions` or `layout`, so style-edit used its defaults. visual.py
  writes `transitions` from the creator's transition cuts (whip, match, mask, dissolve as push, match,
  wipe, fade; absent when they only cut) and graphics.py writes `layout` `{"mode": "split", "seam"}` when
  the graphics own the top panel over a speaker below it. `editplan.py blend` carries them with pace and
  layout. Colour already reaches style-edit through `graphics.palette`. Test: `visual.py demo`,
  `graphics.py demo`, `editplan.py demo`.
- ai-editor ran its independent work one item at a time. Measured on a 14-core Mac, before -> after, same
  inputs: style-edit `capture.mjs` (6 page captures, 3 logos, a repo card, a YouTube thumbnail) 28.5 s -> 8.9 s;
  product-video `crawl.mjs` on a public site (home page and 17 inner pages) 150.5 s -> 48.1 s; `record.mjs
  --states` (4 flows) 27.7 s -> 9.0 s. The pages share one headless Chrome, four tabs at a time
  (`AI_EDITOR_TABS`, 1 turns it off); logos and free sources fetch at once; the crawl reads inner pages while
  it shoots the home page. Same files out (same pages, line counts and state sizes). Screencasts stay one at a
  time (a busy machine drops their real-time frames). No agents here: one Chrome is cheaper than one agent per
  page. Test: `tests/test_record.mjs` (pool order and cap).
- clips edits the chosen clips at once: one `clip-editor` agent (sonnet; Bash, Read, Write, Edit) per clip, all
  launched in one message, each taking its clip through the cut and style-edit to the stills sheet and returning
  a short JSON; then one `stills-critic` per sheet, also in one message. Without subagents the skill runs the
  same steps one clip at a time. On three 23-27 s clips of the sample take (no TypeSafe key, Whisper): 924 s in
  one session -> 112 s (the three agents took 83, 86 and 112 s); input tokens 1.70 M -> 2.00 M (+17%), and the
  main session gets three JSON lines instead of three transcripts and paper edits (peak context 99 K in one
  session, 85-89 K per agent). Test: `evals/clips-fan-out` (three clip-editor launches in one message).
- Hook variants (cut, `references/retake-detection.md`): the variants build, render and verify as parallel shell
  jobs in one call, not agents (the commands are fixed). Two hooks on the sample take: 125 s -> 87 s
  (Whisper's verify is CPU-bound, so two at once is not twice as fast).
- `edit.py` rewrote every renderer file on each stills or render run, so parallel runs could bundle a file
  another run had just emptied. It now copies only changed files, through a temp name. Test: `edit.py demo`.
- A SKILL.md that names an agent must ship it with `model` and `tools` set, and every agent needs `tools`
  (`tests/check_plugins.py`). The unused `teardown-worker` agent is gone (creator-teardown ships its own).
  PRINCIPLES.md "Speed": independent work runs at once, scripts first, agents return short JSON.

- creator-teardown ran every video one after another. Transcription, downloads, the Gemini look calls and the
  visual, look and graphics measures now run several videos at once (a quarter of the cores, 1-4; `CT_JOBS=1`
  turns it off), and SKILL.md starts `gemini.py look --no-merge` beside `transcribe`. Measured on a 14-core
  Mac, `--top 3` (5 videos), every script step: a TikTok creator 425 s -> 119 s, a YouTube Shorts creator
  364 s -> 167 s. Test: `parallel.py demo` (via `fetch.py demo`).
- creator-teardown ships a `video-analyst` agent (haiku): one per video, launched together, each returns a JSON
  beat map (labels, second marks, words, WPM, hook, close, graphics) from the files the scripts wrote. The main
  session merges summaries instead of reading every transcript; without an Agent tool it reads
  `transcripts/<id>.timed.txt` (new: a line a sentence or pause with its start). Test: `fetch.py demo`.
- "Winners" lines compared one video against two and said "every winner on that side". A side with under 2
  videos is now "not enough" and prints no line. Test: `report.py demo`.
- The graphics kinds prompt assumed a talking head, so on a vlog or challenge video Gemini called crops of the
  camera shot (people, ceilings, trees) "b-roll": a measured run reported 16 graphics where there was 1 logo.
  Crops of the main shot are now "part of the set" and b-roll must be an inserted clip; the same run keeps
  only the logo. Test: `gemini.py demo`.
- The AI-tell scan flagged a BAN "flat saturated ground" from the camera footage (a red store wall) when
  graphics were on screen 1% of the time. Palette tells now need graphics on 5% of the runtime. Test:
  `report.py demo`.
- look.md printed `Captions settle in None s.` and Python dicts for cut and sound kinds. It prints
  `hard 56%, jump 7%` and leaves out unmeasured numbers. Test: `look.py demo`.
- YouTube transcripts said `0s - 0 wpm` (a YouTube listing carries no durations) and the cost line said
  `~0s audio`. The header takes the transcript's own length. Test: `fetch.py demo`.
- A download that failed (YouTube 403, TikTok "unexpected response") was printed and skipped, so the teardown
  silently measured 4 videos of 5. Each download now retries once and a failure ends with the ids and the
  `--ids` retry line, exit 1. Both failures from the measured runs recovered on the retry.
- A private TikTok account (or one TikTok hides from yt-dlp) and a misspelt handle both said "update yt-dlp".
  The hint now names the cause: private, missing account, rate limit, Instagram login wall. Test: `fetch.py demo`.
- Gemini: a 429 after the retries said only `Gemini HTTP 429`, and a network drop was a traceback. Both now say
  what to do (wait a minute and rerun, cached videos are skipped; check the connection).
- Blending creators: `camera` stayed with the heaviest creator even when `--pace` named another, `hook` and
  `sound` belonged to no part, and kind percentages averaged only where both had the key (cut kinds summed to
  114%). `camera` goes with pace, `hook` with visuals, `--sound` is a part, and a missing kind counts as 0%.
  Test: `editplan.py demo`.

- Skills ran the venv as `~/.ai-video-editor/venv/bin/python` (ignoring `AI_EDITOR_HOME`) or
  `%USERPROFILE%\...\python.exe` (which Git Bash does not expand). Every skill now runs scripts with
  `python3 "${CLAUDE_PLUGIN_ROOT}/lib/ai_editor/run.py" <script>` (`py` on Windows; creator-teardown ships the
  same `run.py` in its scripts), which finds the venv under `AI_EDITOR_HOME` and falls back to the running Python
  with a note before setup. creator-teardown's own venv fix line prints the real folder, quoted. Test:
  `check_plugins.py` FAILs a SKILL.md, reference or agent that hardcodes `~/.ai-video-editor/venv` or
  `%USERPROFILE%`, and the two `run.py` copies differing; `run.py demo`.
- style-edit's where-to-render question marked no option recommended, against PRINCIPLES.md "Asking". Both now
  say it is the one exception (only the user knows their time and money).
- "No Chrome Headless Shell" (style-edit table, `capture.mjs`) said run `edit.py stills`, which needs a plan
  that does not exist at step 3. Both now point at `setup.py remotion`, which installs it.
- `route.py` crashed with a traceback on a rejected key or a TypeSafe outage. Picks are left null with the
  error printed, as with no key, and a highlight falls back to the printed blocks. Test: `route.py demo` (a 401
  leaves every pick null and no highlight).
- creator-teardown quick mode said "about a minute per creator". It now lists exactly what it runs (Step 1
  `list`, Step 2 with `--top 5`, Step 3b, Step 3c; no `metrics.py` or written passes, which settles the clash
  with Step 3's "always run") and the measured time (now about 3 minutes, see the parallel entry above).
- `agents/template-filler.md` read `${CLAUDE_PLUGIN_ROOT}/...`, which may reach an agent unexpanded. The caller
  (style-edit step 3) now passes the full path of `shapes.md`. Test: `check_plugins.py` FAILs an agent that uses
  `${CLAUDE_...}`.
- A rejected TypeSafe key (401/403) exited 4 like "no key", so the cut told the user a key would help. It now
  exits 5 with "TypeSafe rejected the saved key ... save a new one"; an outage stays 4. Test: `test_retakes.py`
  (401 exits 5, 503 exits 4, both write candidates.md).
- `candidates.md` flagged "like" in "models like Claude" as a filler and "a lot of tokens and" before "a lot of
  money and time" as a retake. "like" is a filler candidate only when set off (a pause or comma, after
  "and"/"so"/"was", or opening a clause); a repeat whose first run finished its item and ends in "and"/"or" is a
  list. On the sample: both gone, every other candidate unchanged. Test: `test_retakes.py` (the sample's words).
- A network error during Scribe transcription ended in a traceback. It now prints "ElevenLabs unreachable ...
  or use --engine whisper" and exits 3. Test: `test_media.py` (a URLError exits 3 with the message).
- Whisper could fold a spoken repeat into one stretched label, so no span could quote it and only verify saw it.
  `transcribe.py` now lists every label holding far more voiced audio than its word (`build_timeline.unheard`:
  more than twice a speech-rate length and that length plus 0.5 s), transcribes that stretch again on its own and splices in the
  words when it hears more than one; when it hears none (or on CrisperWhisper), the word keeps `unheard_s` and
  transcript.txt shows `[N.Ns of speech not transcribed]` after it (`retake-detection.md` says what to do). On
  the sample: "AI" over 51.18-52.66 s came back as the hidden restart "I'm up. Jeff is just new a -". Test:
  `test_build_timeline.py` (the sample's "content" over 117.7-119.4 s is listed and re-heard; a long label over
  silence is not; nothing re-heard is marked; one word back is a drawn-out word).
- `login.mjs` found Chrome only at fixed paths, and `check()` then spawned nothing with no message. It now also
  looks on PATH (snap and distro Chromium, a portable install), at Chromium and Edge on a Mac, and at Edge on
  Windows, and says what is missing. Test: `tests/test_record.mjs` (PATH on Linux, snap, Edge and PATH on Windows).
- Linux fix lines were apt-only. setup and creator-teardown now print the dnf (Fedora) or pacman (Arch) line
  when that is the package manager on the computer. Test: `setup.py demo`, `fetch.py demo`.
- The cut render's concat list broke on a `'` in the temp path (a user name like O'Brien). It is quoted the way
  ffmpeg reads it. Test: `test_media.py` (a render through a temp folder named `it's tmp`).
- System yt-dlp preferred over the pinned venv copy: already fixed (`links.ytdlp`, `fetch.ytdlp` take the venv's
  first).
- `setup.py doctor` said FIX "installed before version pins" on a working install with no `env.json` and sent
  the user to `repair`, a full reinstall. When what is installed matches the lock (every unconditional pin
  present, every installed pinned package at a pinned version; remotion at its pin), doctor records it in
  `env.json` instead; real drift is still a FIX. Test: `setup.py demo` (a lock-exact install is recorded and
  shows no drift; a wrong yt-dlp or a missing one is not recorded).
- Captions went back to white about 0.3 s before a leaving scene's paper was gone (the ink ended halfway
  through the exit). The ink now holds until the scene's ground is gone from under the captions, per exit
  (iris, match, push, wipe, block, fade; `remotion/src/ground.ts`); a scene held under the next keeps it to its
  end. quality.py skips inked pages up to the scene's end. Test: `tests/test_record.mjs` (halfway through an
  iris out the ground still covers a caption at 75%; nearly closed it does not).

- Caption pages wrapped to two lines and mixed sizes inside one page (the sample's "down competitor ads",
  "for one substitute"): the stressed word was drawn 1.15x bigger and a page could wrap to two lines. Now a
  page is one line at one size (`max_lines` defaults to 1, fitted at the stressed weight with room for the
  active word's pop, never wrapped); the stressed word draws in the emphasis colour and one weight heavier,
  never bigger (`emphasis_scale` is no longer read). `check.py render` counts the lines of every page and
  FAILs one over `max_lines`. On the sample: 6 of 58 pages on two lines before, 0 of 57 after. Test:
  `quality.py demo` (a page on one line reads 1, wrapped reads 2); `caption_lines` on the old sample
  render finds the 6 pages.
- The opening card was the site's headline as a sticker with its lines touching and a kicker too small to
  read. capture.mjs re-sets a sticker sentence at leading 1.2 or more and drops the page's emoji; plan.py
  leaves a line under 28 px x-height out of a sticker cut from a shot; `check.py plan` FAILs a sticker that
  still shows one, and a capture on the hook (first 3 s) with no `find` mark. plan.py now keeps each mark's
  `find` in the plan for that check. Test: `tests/test_record.mjs` (a 0.85 line-height headline with an
  emoji: leading 1.20, no emoji), `check.py demo` (the sample page's 58 px kicker over its 212 px headline is
  left out of the crop; a hook capture without `find` FAILs, with it passes, also after planning).
- Two pacing rules contradicted each other in style-edit ("a card every 4-6 s", "most sentences get
  nothing") and the sample had 11.5 s (10.6-22.1 s) with no card. One rule now: a card where a sentence names
  something real, never two at once; no stretch without a card over `card_gap_s` (10 s, or twice a copied
  creator's measured gap, `120 / graphics.per_min`). In a longer stretch that names nothing, plan.py adds a
  zoom change at least every 5 s instead of a made-up visual, and prints what was named there from
  beats.json; `check.py plan` WARNs a longer stretch that names something or holds still over 5 s. On the
  sample the "decisions" and "40 to 200 times faster" lines now show the TypeSafe pages that say them:
  longest stretch with no card 11.5 s before, 8.4 s after; 5.3 cards a minute before, 6.6 after. Test:
  `plan.py demo` (a sparse creator's zooms get a change every 5 s inside a quiet stretch, untouched outside;
  `card_gaps`, `card_gap_s`), `check.py demo` (a named thing in a long gap WARNs, a moving frame with nothing
  named passes, a still one WARNs).
- `check.py render` WARNed caption contrast (4.36:1 at 20.77 s) that "plan again" never fixed: plan.py aimed
  at 3.3:1 (the FAIL line) while the render WARNs under 4.5:1. plan.py now aims at 4.7:1. On the sample the
  worst caption reads 11.7:1, no WARN. Test: `plan.py demo` (mid-grey footage at 4.48:1 gets a treatment).

- Explaining cards on vertical rendered small and off centre (backlog Now 1). plan.py placed a `flow` as a
  box in the 21%-tall band above the head (its cards pushed right, `check.py render` FAILed it at +5.6% while
  `check.py plan` passed), and a `logo_cluster`'s logos at about 6% of the width at the frame edges. Now on
  vertical a `flow` is always a full-frame scene (an `icon_burst` sits in the split panel), as style-edit
  step 3 says; the diagram centres its cards and, in a portrait box, stacks the task chips over the source
  instead of a lane to its left and lets the cards grow to 340 px (from 240). A vertical `logo_cluster` gets `band` [17, 83] and `size` 20: logos 20% of
  the width, spread over a band centred on the frame, above the head. A `logo` card leaves when its sentence
  ends. `check.py plan` estimates where a vertical flow or logo_cluster draws (the renderer's layout) and FAILs
  one under 60% of the width or off centre; `check.py render` FAILs the same, and both point the fix at the plan.
  While a scene is landing or leaving, captions keep their own colour (the scene's ink only once its
  transition is half done), and quality.py does not read inked scene captions as white ones. Logos: Simple
  Icons, then the site's own SVG or apple-touch icon, before the 256 px favicon service (the sample's
  TypeSafe logo is now its 400 px PNG). Test: `check.py demo` (the sample's flow in the band FAILs with a
  plan fix; as a scene it passes; a cluster without its band FAILs, with it passes), `plan.py demo` (layouts,
  the band, a logo off at its sentence end), `tests/test_record.mjs` (logo source order).
- `profile.py style edits/<name>` crashed with `FileNotFoundError` on every first video, because start runs it
  before cut makes the folder (backlog Now 2). It now creates the folder. Test: `profile.py demo` (a missing
  `edits/new` exits 0 and holds `style.json`).
- Whisper's stretched word labels sent the cut into a false loop (backlog Now 3). A label far longer than the
  word can be said in (over twice a speech-rate length; an "if" at 0.7 s, an "I" at 3 s) is fitted to where
  the audio has energy in or just after it, so a pause cut no longer "clips" a word the render plays.
  `build_timeline.py` prints the fitted labels and keeps them in `report.json`; `paper-edit.md`, `words.json`
  and `verify_cut.py` all judge the fitted words, so they agree. Alternate hooks match on the word sequence:
  a take whose first word Whisper hung on the phrase before it ("more tips I | built a model router") is
  found, and no other candidate reaches into it. Test: `test_build_timeline.py` (a 3 s label ahead of its
  audio: a false CLIPPED before fitting, none after, the paper edit plays the kept words) and
  `test_retakes.py` (the sample's Whisper words, `testdata/sample-whisper.json`: the late hook run is found
  from 179 s with the stray "I" attached).

- `login.mjs logout ..` deleted the whole editor folder, and `logout /` every saved login (backlog Now 1).
  `domainOf` fell back to the raw text. Now a site must be a plain hostname (or an http(s) URL whose host is
  one), and the profile folder must sit directly inside `<home>/browser/`; anything else (`..`, `/`, empty,
  `.`, `a/b`, a drive letter, `%2e%2e`) exits 2 and deletes nothing. `where`, `check` and `login` use the
  same check. Audit of every other delete in the repo (`rmSync`, `rmtree`, `unlink`, `os.remove`): each
  works on a temp folder or a fixed name inside the edit folder; none takes a path from the user. Test:
  `tests/test_record.mjs` (in a temp `AI_EDITOR_HOME`, 12 bad names exit non-zero and the home and both
  profiles survive; `logout https://www.example.com/settings` removes only `browser/example.com`).
- An ordinary download error asked for the browser login (backlog Now 2). `links.py`'s `LOGIN` matched
  the bare "age" in "webpage", "image" and "storage". It now matches whole words and real gate messages
  (sign in, login, private, members-only, age-restricted, confirm your age). Test: `links.py demo`
  ("Unable to download webpage: HTTP Error 404" is not a login; "age-restricted" and "Log in for access" are).
- The product-video music step ran a bare `yt-dlp` with `--cookies-from-browser chrome` behind
  `--yt-cookies`. It now runs the venv's pinned yt-dlp (`links.ytdlp()`, which also prefers the venv over a
  copy on PATH now), never passes cookies by default, and stops with `LOGIN:` when the site wants a login,
  so the skill asks in the question box before `--cookies-from-browser <browser>`. Test: `product.py demo`
  (the default command has no cookies flag; the named browser goes through only when given).
- Keys from the working folder (backlog Privacy). `keys.py` and creator-teardown's `transcribe.py` read a
  `.env` in whatever folder Claude Code started in, so another project's key could be billed. Now only the
  environment variable and the key file (`$AI_EDITOR_HOME/.env`, else the shared one). Test: `keys.py` and
  `fetch.py demo` (a `.env` with a key in the working folder is not read).
- Key files are created readable by the user only (0600) instead of written and then chmodded: `keys.py`
  (`write_private`), `setup.py awskey` (aws.env) and creator-teardown `fetch.py setkey`. Test: `keys.py`,
  `setup.py demo`, `fetch.py demo` (umask 0 and chmod disabled: a new file is still 0600).
- GitHub renders no longer run `gh auth setup-git`, which rewrote the user's global git credential helper.
  The render repo gets its own `credential.helper` (`git config --local`, cleared, then `!gh auth
  git-credential`). Test: `edit.py demo` (no `setup-git` in `github_push`; every credential command is
  `--local`).
- Cloud renders delete the uploaded footage after the download. GitHub: `github-fetch` deletes the `media`
  release (and tag) and the run's artifacts; the video artifact is kept 1 day, not 7. Lambda: `render.mjs
  lambda --cleanup` deletes the deployed site (the footage) and the render's objects from S3. style-edit
  asks once "Delete the uploaded footage from <GitHub|AWS> after rendering?" (Yes recommended) and keeps
  the answer as `cloud_cleanup` in the profile; with no, the run says where the footage is. Modal already
  deleted its volume folder. Test: `edit.py demo` (a mocked `gh` deletes the release and both artifacts,
  never the repo) and `tests/test_record.mjs` (a mocked Lambda client gets `deleteRender` and `deleteSite`,
  called only after `downloadMedia`).
- Saved logins are shown: `setup.py doctor` lists each logged-in browser profile with when it was last used
  and how to delete it ("log me out of <site>"), and setup asks whether to delete them. product-video says
  where the login is kept at the end of a logged-in run and offers `logout` once the video is approved.
  Test: `setup.py demo` (two profiles listed with their age, a folder with no profile left out).
- Linux captures kept Chrome's sandbox off on every site. `capture.mjs` and `record.mjs` now launch with the
  sandbox and turn it off only when a probe launch fails with a sandbox or namespace error (blocked user
  namespaces, running as root), and say so. Test: `tests/test_record.mjs` (`noSandbox`: on for a working
  sandbox and for an unrelated crash, off only for a sandbox error on Linux, never off on Mac or Windows).
  The Remotion renderer, which opens only the local bundle, is unchanged.
- The live preview took requests from any page. `preview.py` now binds 127.0.0.1 only (checked) and puts a
  random token in the URL; the page gets it as an HttpOnly, SameSite=Strict cookie, and every request
  without it (page, script, state, media, changes, Render) gets 403. Test: `preview.py demo` (a real
  server: no token is 403 on every path and writes nothing; the token then reads and writes).

- Alternate hooks recorded after the call to action stay out of the main cut (backlog Next). A take that
  ends with more takes of the opening line had "last take wins" moving the hook to the end. `retakes.py
  propose` now finds them (more than 40 s after the opening, at the end of the recording, each under 30
  words), cuts each from the main cut as `alt_hook` (never judged as a retake), keeps the hook at the start
  (its last good take there, as before) and lists them in `hooks.json`; `candidates.md` lists them without
  a key. After the cut is approved the cut skill asks once whether to render one version per hook:
  `retakes.py hook edits/<name> <n>` writes `edits/<name>-hook<n>/` (same body, the opening cut, that
  alternate kept) with `lead.json`, which `build_timeline.py` plays first. Test: `test_retakes.py`
  (opening, body, call to action, then two more takes of the opening: the hook stays first, both late
  takes are one `alt_hook` span, the main cut ends on the call to action, and the hook-2 variant opens on
  the body with alternate 2 kept and the others cut; `lead_first` moves and splits frame ranges).
- Key paths with `AI_EDITOR_HOME` set (backlog Next): README troubleshooting no longer gives
  `plugins/ai-editor/...` paths that exist only in a cloned folder; it says what to ask Claude, with the
  path for Way 1 marked as such, and a "Where are my keys?" row. `style-edit/references/contracts.md`,
  the `gemini.py` docstring and the cut `transcribe.py` docstring say `$AI_EDITOR_HOME/.env` when it is
  set; the transcribe "no ElevenLabs key" error names the file it actually read.
- Opt-in loudness fix (backlog Next): the sample take plays at -24.7 LUFS and every first render WARNed
  with no fix. When `check.py render` WARNs on loudness, style-edit asks once, default "leave my audio as it
  is"; on yes, `quality.py normalize <render>` writes `<render>-normalized.mp4` with one gain to -14 LUFS,
  never past a -1 dBTP peak, no compression, limiter or denoise, the original left as it is. Test:
  `quality.py demo` (`gain_db`, and a -30 dB tone normalized to -14 +-0.5 LUFS).
- doctor's key lines say `Say "add my <name> key": setup saves it from your clipboard`, the same one
  instruction as setup step 5, instead of "Run in a terminal: ... setkey" (backlog Next). Test:
  `setup.py demo` (`key_line`).

- Fewer bytes before the first step (backlog Next, cost). Each skill's required reads (SKILL.md plus every
  file it says to "Read ... first") now fit a budget that `tests/check_plugins.py` enforces: start 12 KB,
  cut 15 KB, style-edit 25 KB, product-video 30 KB. Before and after: start 15.6 to 12.0 KB (the intake
  tables moved to `start/references/intake.md`, read only when `profile.py missing` prints an id), cut 17.7
  to 15.0 KB, style-edit 39.5 to 23.1 KB, product-video 21.9 to 22.0 KB. The shapes Claude writes live in
  one short file per skill: `style-edit/references/shapes.md` (images.json, visuals.json for every pick,
  the rules plan.py enforces; 4.1 KB, read first instead of the 20.5 KB `visuals.md`, and step 3 points
  there instead of the 23.1 KB `contracts.md`, now marked for people), `cut/references/shapes.md`
  (spans.json, out of `retake-detection.md`), `product-video/references/shapes.md` (brief.json,
  story.json beats). The `template-filler` agent reads shapes.md too. Test: the new check fails on the
  old files (start 15,565, cut 17,651, style-edit 39,524 bytes) and passes on the new.
- product-video's brief names `product.py copy` (backlog Next): step 1 runs it after the home-page crawl,
  and it now prints a `tagline:` line (the site's description, else its h1) and a `nav:` line before the
  headings, so the options come from it and Claude never reads `site.json` (about 20 KB). crawl.mjs says
  `logo text "Acme"` for a wordmark logo instead of `logo undefined`. Tests: `product.py demo`
  (`brief_lines`), `tests/test_record.mjs` (`logoNote`).
- Captions join Whisper's hyphen tokens: "one", "-for", "-one" is one word, "one-for-one", in one caption
  (it showed as "one -for -one"). plan.py joins any token starting with "-" to the word before it before
  chunking. Test: `plan.py demo`.
- The stills sheet runs in time order with no gaps in its numbers: each tile is "N  what it shows  time
  kind" (card N is `plan.cards[N-1]`). It showed "1-opening 0.50s" before "2-caption 0.23s" and skipped 3
  when there was no zoom. Test: `sheet.py demo`.
- `check.py render` with an empty style file (the no-creator default) says it is the default style instead
  of "no --style". Test: `check.py demo`.
- clips fetches a link with `links.py fetch` (the venv's yt-dlp; setup does not put yt-dlp on the PATH)
  capped at 1080p (`--max-height 1080`): step 1 ran bare yt-dlp at up to 2160p, several GB for a
  20-minute talk cut to 1080x1920. Every yt-dlp fallback format now carries the height cap. Test:
  `links.py demo`.
- clips shortlist "names:" lists real names: the profile's names and capitalised words that do not start
  a sentence (a sentence that ends on a pause with no full stop counts), are not single letters and are not
  also said in lower case. It listed "And", "So", "What", "T". Test: `clips.py demo`.
- Teardown measures print one line, not their JSON. `graphics.py measure` (246 lines of JSON on the audit
  run), `visual.py measure` (40) and `sound.py measure` (29) each print one summary line ending in the
  style.json path and the block's name; `--json` prints the full block. `graphics.py merge` does the same,
  and `gemini.py kinds` prints its kinds on one line. Test: each script's `demo` asserts the summary is one
  line with no JSON.
- Teardown look.md reads right without a Gemini key. The font line says "not named (no look pass ...)"
  instead of the "[from the look pass]" placeholder. Graphics numbers come from one source: graphics.py's
  per-card measure (new `graphics.share_pct_measured`, the hold over runtime report.py shows per video)
  when it has run, else look.py's frame estimate labelled as such (the audit's "on screen 55%" next to
  "winners 2, control 0" came from the two sources). look.md names each AI tell with its level and where it
  fired. `report.py build` rewrites look.md from the final style.json (it stopped before graphics, sound and
  the tells). The palette tells read `graphics.palette`, the palette look.md prints and ai-editor copies,
  not `crop_palette` (the colours inside captured pages): a black and brown palette no longer gets
  "purple-blue" or "cream-paper-ground". Tests: `look.py demo`, `report.py demo`.
- Teardown says what `--top N` downloads: SKILL.md says N plus 2 control videos (`--top 5` is 7, the
  default 10), and `visual.py download` and `fetch.py transcribe` print the count first ("5 most-viewed +
  2 control (closest to the median) = 7 videos"). Test: `fetch.py demo`.
- `profile.py set` takes several answers in one call: `set platform=youtube sound.music=false
  'names=["X"]'` writes them all and prints one line (an intake took 12 calls, each printing the full
  path). The old `set key value` form still works, and a value may hold `=`. start's `intake.md` shows it.
  Test: `profile.py demo` sets four pairs, one a URL with `=` (the old code stored `"sound.music=false"`
  under the key `platform=youtube`).
- doctor checks free disk: under 3 GB it FIXes with the reason (setup installs about 1.5 GB, the cutout
  writes about 0.5 MB a frame, about 0.9 GB a minute at 30 fps) and what to delete, and ends "Not ready".
  Test: `setup.py demo` feeds `disk_row` 5 GB (ok) and 2.9 GB (FIX with the reason).
- Isolated runs never touch real keys: with `AI_EDITOR_HOME` set, both plugins read and save keys in
  `$AI_EDITOR_HOME/.env` first and never open `~/.config/creator-teardown/.env` (`keys.py`, and
  creator-teardown's `transcribe.py` key lookup that `fetch.py` and `gemini.py` share). Test: the
  `keys.py` self-check finds a key in a temp `AI_EDITOR_HOME`, saves there, and finds none once that file
  is gone.
- README: the laptop render is no longer "the slowest option". On the 46.8 s sample `edit.py estimate`
  gave laptop 63 s, Modal 2.0 min and GitHub Actions 7.7 min, and the laptop render took 42 s.
- Product film: no blank frame, no headline cut by the edge, a wrong step number explained (backlog Now 1).
  The framing check now reads every frame of the plan for content (`journey.blank_frames`: the same edge
  cells as the fill guard, over every page the frame touches, moves and state changes included; under 4% is
  blank) and fails any held line of text cut by the frame edge where no edge fade covers it (a headline cut by
  the top or bottom edge deeper than the fade's 12% of the short side used to pass as "every frame holds").
  The planner fixes both: a held framing is re-framed as before, and a move that crosses a blank frame lifts
  higher (a "lift" on the key it moves to, raised each replan round) until the frame keeps product in view;
  what is still blank or cut FAILs `product.py plan` with its times. A beat's `steps` (or `after`) past its
  flow's steps exits with one line naming the beat, the flow and each valid step (`0 click 'text=Search'; 1
  write 'github'`) instead of an `IndexError`; `story.md` says the numbers skip waits and auto scrolls. Tests:
  `journey.py demo` (a bottom-cut headline fails and replan clears it; a move down 1800 px of page whitespace
  fails with blank frames and passes once lifted; `"steps": [5]` gives the one-line message). Four real
  stories (two sites, both aspects) plan with no new failure.
- Captures on vertical read on a phone (backlog Now 2). plan.py measures a capture card's evidence text (the
  lines under its marks or highlight, else its headline) from its DOM line boxes at the size the card draws it
  (`capture_xh`: line box x 0.42, at the browser window's, shot's or sticker's own fit). On 9:16 a shot or
  browser capture under 28 px x-height becomes a sticker cropped to that evidence, the crop taking the band's
  shape at the largest size that holds it (never past 1:1), every line whole. `check.py plan` FAILs a capture
  card still under 28 px on vertical (the plan used to pass with 0 FAIL). Test: `check.py demo` with the
  audit's two browser captures planned as boxes about a fifth of the frame tall: 22 and 16 px, both FAIL;
  after `readable_captures` 39 and 53 px, no FAIL. With no head found, a capture on vertical takes the
  overlay band (4-96% wide, from 10% down) instead of the 72%-wide default box. `tests/smoke.py`'s page
  capture is now a sticker on its first sentence: example.com's body text as a shot read at 4 px.
- Tests clean up: `tests/smoke.py` and `tests/golden.py` delete their temp folder on success (they kept
  every one outside CI: 1.6 GB of `ave-smoke-*` and 467 MB of `ave-golden-*` on one machine) and keep it
  only on failure, printing its path. The Linux golden stills take the card timing change.
- The no-creator path renders a lively edit (backlog Now 1). "No creator" is the recommended answer, so it
  has a style of its own: `profile.py style edits/<name>` writes `DEFAULT_STYLE` when the profile has no
  creators (it used to exit `no creator style.json found`), and `plan.py` plans with it when style.json is
  missing or empty, with a one-line note instead of a `FileNotFoundError`. The default follows PRINCIPLES
  (smooth, overlay-first) and takes each number from the median of three measured styles: punch zooms to
  1.18 that the renderer eases (never a one-frame snap), 9.5 a minute on sentence starts, the smooth
  personality, 3-word lower-case captions at 5.5%, no stroke unless the footage needs one (style-edit
  `references/plan.md` "No creator"). New `zoom.max_hold_s` (5 s in the default): a long sentence still
  gets a zoom change on the word nearest its middle. A zoom change never lands during a card's entrance
  (`plan.clear_entrances`), and cards are placed off the head as drawn under the zooms, inside the same
  14% side margins `check.py plan` holds (logos could land under the right rail or behind a zoomed head).
  A slow push was tried first: the render check read the speaker's own movement during a 0.8 s push as a
  surge. The outline-jitter check skips frames where a cut or zoom moves everything. Tests:
  `profile.py demo` (no creators writes the default; now in `tests/demos.sh`), `plan.py demo` (a missing
  style plans with a note, the default puts a zoom change at least every 5 s on a 47 s cut where `{}`
  planned none, a logo beside a zoomed head clears it). Sample take, no creator, end to end: 7 zooms and
  4 cards, `check.py render` 0 FAIL and no "nothing moves" (was 0 zooms and "nothing moves for 32.4 s").
- plan.py's output passes check.py render (backlog Now 2). Contrast: plan.py aims at `CONTRAST_TARGET`
  3.3:1, the FAIL line plus 10%, and quality.py takes its FAIL line (`CONTRAST_MIN`, 3.0) from plan.py, so
  the two cannot drift. "Plan again" now changes something: `check.py render` lists the caption pages it
  read under 3.3:1 (`caption_contrast.low_at`), and the next plan.py run gives each one the next step
  (shadow, stroke, backing), kept in `contrast.json` and read once per check. Card timing: plan.py,
  the renderer and the render check share one lead model: an overlay starts `CARD_LEAD_S` + `OVERLAY_LEAD_S`
  x k before its word (0.1 + 0.07 s, the time the drop-in takes to carry half its ink), and motion.ts
  starts the drop-in there from the same two numbers (it was 0.3 s x k, so captures landed 0.19-0.28 s
  early). `plan.py demo` fails if motion.ts drifts from plan.py. Tests: `plan.py demo` (a grey the shadow
  lifts only to 3.15:1 now gets a stroke, every pick reaches 3.3:1, a low page steps up once per check).
  Sample take: captures land 0.12 and 0.13 s before their words, no "before its word" WARN. Golden
  stills (darwin) updated: the terminal card starts 0.23 s later, so its typing is one letter behind at
  the still. Linux goldens need the CI `golden-out` artifact.
- Misheard names are not cut errors (backlog Now 3). `verify_cut.py` matches the second pass to the cut's
  words by time (`textnorm.pair_by_time`): a kept word heard differently at the same time is listed
  under HEARD DIFFERENTLY ("jev -> jeff x4, claude -> cloud"), never MISSING, so there is no `--pad`
  rebuild for it. New `retakes.py captions edits/<name>` builds captions.json (and captions.txt to
  proofread) from the second pass's words and times, with each word it heard differently spelled as the
  approved cut text has it, the profile's `names` spellings, and every `retakes.py fix` applied (fix now
  keeps its pairs in `fixes.json`). style-edit step 2 runs it instead of copying cut.transcript.json and
  proofreads captions.txt, the file captions are built from. `check.py render` no longer LOOKs at a
  caption that matches the cut text. Tests: `test_retakes.py` (captions take "Jev" and "Claude" with no
  fix call; a fix applies to a later captions run; a misheard name is HEARD DIFFERENTLY, a word with
  nothing heard at its time is still MISSING). Sample take: verify prints 0 MISSING (was 6), and
  captions.json holds "Jev" x4 and "Claude" with no fix.

- No half-cut text at the frame edge (backlog Now 1). `record.mjs --states` records each state's
  text line boxes from the DOM (Range.getClientRects per text node, one box per line inside one
  block, overflow-clipped and hidden text left out) and its pictures' boxes; OCR reads text inside
  pictures, and whole states recorded before this. Each held framing keeps every line wholly in
  frame or out: the focus grows to the lines it holds part of, then the camera shifts or widens within
  the key's limits and the resolution floor, never onto emptier ground (`journey.text_guard`); a
  line it cannot clear, off the focus, fades out at that edge (`journey.edge_fades`, drawn by
  Journey.tsx); a cut line on the focus FAILs the plan. `product.py check` reads the render with OCR at
  2 fps: a word running into the frame edge is a WARN, on the focus a FAIL. Style-edit captures:
  `capture.mjs` grows a shot's clip so no line crosses its edge (`snapClip`) and lists the PNG's
  line boxes; a sticker's crop keeps every line whole (`plan.py whole_lines`) and `check.py` FAILs a
  crop that cuts one. Tests: `journey.py demo` (a framing that cuts a line fails, the guard re-frames
  it, an unclearable line gets an edge fade, the OCR edge rule), `check.py demo` (a sticker trim that
  cuts two lines fails, the planned crop passes), `tests/test_record.mjs` (snapClip; the DOM line
  boxes on a page with two columns, an overflow clip and hidden text). linear.app 16:9 and nextwork
  9:16 re-rendered as v7: cut-text WARNs 6 to 0 and 6 to 1 (a filter chip the page scrolls under its
  own edge), 0 FAIL, meter inside the Linear bar (judder 0, stops 0.4 and 0.23 per 10 s, jerk p95
  1888 and 1436). Where a paragraph sat beside the focus, the framing is now wider, so the type is
  smaller.

- Product films, v6 (backlog item 9). Sparse dark sites: the plan estimates how much of each framing
  is product (edge cells of the states on screen, the measure `check` uses) and re-frames any under
  50% tighter onto the busy part, its focus kept whole and above the words (`journey.fill_guard`); a
  flow whose first action is far down its page starts there instead of the camera falling thousands
  of px down it. linear.app, re-crawled and run end to end with the beats flow, passes the fill check
  (0 FAIL; the old shot film filled 12-44%). Resolution: states were already 3x on desktop and phone;
  every layer now records its picture's own px per page px and the per-frame framing FAILs any frame
  that shows a state past it (`journey.py demo` covers it); after the plan each state is cut to what
  the camera shows of it (`journey.crop_layers`, Journey.tsx draws the crop). The score follows the
  cut: a section per story beat (pads on the hook, the groove on actions and results, the fullest on
  the payoff), the chord changing where a beat starts, voice-led pads, a bass line that steps into
  each change, brushed ticks under 3.5 kHz, pads breathing with the sub, a riser into the payoff and
  the tonic ringing over a low tonic and a bell on the logo; typing ticks 6 dB louder (`sound.py demo`
  checks the hook has no pulse, the groove arrives with the first action, the tone sits in Linear's
  trailer's bands, and voice leading). The fade to the logo no longer repeats a frame: the ground
  fades in on a straight ramp and the canvas out on sine.in, so no ease-out tail rounds to a held
  frame (meter: judder 0).

- Pinned everywhere. The matting image on Modal (`matte.py --modal`) installed numpy, opencv and
  onnxruntime unpinned; it now installs requirements.lock's lines for them and what they pull in,
  hash-checked (`--no-deps --require-hashes`), built by the new `lib/ai_editor/lock.py`
  (`matte.py demo` records the image spec and fails on an unpinned package or a version off the
  lock). `modal_render.py` installs no Python packages (npm ci from package-lock.json), so it was
  already pinned. creator-teardown on its own printed `pip install faster-whisper numpy ...
  yt-dlp` and, past 90 days, `brew upgrade yt-dlp`: its doctor now points at ai-editor's
  `setup.py bootstrap` / `repair` when that plugin is installed, and otherwise at its own
  `requirements.lock`, ai-editor's exact pins for what it uses (yt-dlp, faster-whisper, numpy,
  pillow, opencv, the OCR engines) with hashes. `tests/check_plugins.py` fails when that copy
  drifts (`python3 plugins/ai-editor/lib/ai_editor/lock.py teardown` rewrites it); `fetch.py demo`
  fails on any unpinned, brew, pipx or winget install line. fetch.py now uses the venv's pinned
  yt-dlp before one on PATH.
- Weekly CI (`.github/workflows/weekly.yml`, Mondays). `yt-dlp`: lists one TikTok and one YouTube
  video with the pinned yt-dlp and with the lock re-resolved to the newest yt-dlp; a list the pin
  fails and the newest passes opens (or comments on) a "Refresh requirements.lock" issue and fails
  the run. `python-new`: the lock and every demo on the newest released Python, allowed to fail,
  reported in the run summary. The demo list moved into `tests/demos.sh` (check.yml and weekly.yml
  both run it; it gained `lock.py demo` and `matte.py demo`). RELEASING.md "Refreshing the lock":
  the monthly refresh and what to run after it.
- Links. A YouTube `/channel/UC...` (or `/c/`, `/user/`) link now routes to the creator's @handle:
  `links.py route` asks yt-dlp for the channel page alone (`--dump-single-json --flat-playlist
  --playlist-items 0`, under a second) and drops the "read the @name off the channel" note. A
  Spotify episode or show link routes to clips with the same episode's audio from the show's own
  RSS feed: the episode and show names from Spotify's embed page (its oEmbed carries only the
  episode title, and for a show the latest episode's), the feed from the free iTunes Search API
  (exact show-name match), the episode by title; `fetch` does the same. Offline, the old note
  stays. `links.py demo` covers both with canned responses; `links.py live` checks the YouTube
  channel and a long-running public podcast (weekly CI runs it).
- Renders under load (backlog item 10). Once, under heavy load, an `edit.py stills` frame timed
  out in delayRender while fetching cut.mp4 (Remotion's 30 s default). render.mjs now gives every
  delayRender 120 s (stills, renders, chunks, the benchmark), retries a still once on a timeout,
  and renders with half the cores' tabs when the 1-minute load average is over 70% of the cores.
  `tests/smoke.py --load N` runs the smoke test beside N busy loops; it passes at `--load 112` on a
  14-core Mac (load average 130).

- Start in the repo (backlog item 10). Opening a clone or the zip download in Claude Code and
  trusting the folder now loads ai-editor and creator-teardown from that folder: a committed
  `.claude/settings.json` registers the repo as the `nextwork` marketplace by local path (`./`) and
  enables both plugins (checked headless in an empty `CLAUDE_CONFIG_DIR`, git clone and zip alike).
  A root `CLAUDE.md` sends "edit my video" to `start`, and when the plugin did not load, asks to
  install it with the two `claude plugin` commands; it tells contributors to skip all this.
  `AGENTS.md` and `GEMINI.md` open with the same instruction for Codex, Cursor and Gemini. What users
  make in the folder (`edits/`, `clips/`, `product/`, `creator-teardowns/`, root videos) is
  gitignored. README rewritten for someone who has never used a terminal: three ways in with the
  commands per computer, what happens next, what to say and paste for each skill, the cost table
  with estimates marked, troubleshooting from the scripts' own messages, contributing. New eval
  `repo-no-plugin` (offers to install, then hands to `start`); `tests/check_plugins.py` fails when the
  settings entries, the three start paths in README, the AGENTS.md first lines, the GEMINI.md copy or
  the eval's copy of CLAUDE.md drift.
- Skill quality pass. Every first-party SKILL.md is under 250 lines (style-edit 305 -> 230, setup
  283 -> 193, product-video 263 -> 244, creator-teardown 251 -> 242), detail moved one level down
  with a pointer saying when to read it: `style-edit/references/plan.md` (what plan.py does, the
  cutout, sound, music, the check lists) and the live preview into `render.md`;
  `setup/references/keys.md` and `cloud.md` (Modal, GitHub CLI); `product-video/references/brief.md`
  (music rights, logging in); `creator-teardown/references/blend.md` and `outputs.md`. Each skill
  has an "If a script stops" table built from its scripts' own messages. Triggers no longer collide:
  "edit this like @creator" is start's alone (creator-teardown and style-edit dropped it), style-edit
  fires only once a cut exists, cut no longer quotes "edit my video", setup dropped "get started".
  creator-teardown defines the quick mode start and setup call. The question boxes keep to four
  questions a call (start's intake, product-video's brief now three calls), recommended first, and
  setup asks before it starts. style-edit proofreads captions from `paper-edit.md` instead of the
  caption JSON; `retakes.py fix` now fixes `captions.json` and `cut.transcript.json` too
  (`test_retakes.py`). `tests/check_plugins.py` fails a first-party SKILL.md over 250 lines and a
  quoted trigger phrase claimed by two skills' descriptions
- Captions never fail contrast (backlog item 1): plan.py measures the cut behind every caption page
  (at the caption box, through the zooms and pans, 4 samples a second) and, where the creator's look
  would read under 3:1, adds the first step that reaches it: a denser soft shadow, then a 0.1 em stroke
  in the darkest colour of her palette that stands 4.5:1 off the fill (else near-black), then a 0.45
  backing. Per chunk, in plan.json `treat` / `treat_color`; a dark background keeps her plain look,
  and a style with its own stroke or box is left alone. Fixed in check.py render on the way: on a
  bright desk the caption finder took the desk for white text (now its colour tolerance shrinks when
  the footage is close to the fill), and the ring round the glyphs used a square kernel that reached
  past a stroke on every curve (now round). plan.py demo checks the steps on flat colours and on
  bright and dark clips; smoke renders white unstroked captions on a bright desk and check.py
  render passes
- Cut bugs (backlog item 2). render.py "span N: X frames, wanted X+1": build_timeline sized the last
  span from the file's duration, which is the audio's when it outlasts the video (a phone's often
  does), so it asked for frames that do not exist; now the frame count is the video stream's own
  (ffprobe -count_packets). And render.py trimmed on exact frame times, so a container timestamp
  rounded a hair either side of the boundary (a 1/600 s timescale at 29.97 fps) kept or dropped
  that frame, and a video stream starting a frame or two in lost frames from span 0; now it trims
  half a frame early on both edges from the video stream's own start, and the audio follows the
  same offset. Music under the voice: build_timeline used to stop ("only 18 dB apart") and the
  fix it suggested, a fixed `--noise`, found no silence or cut into quiet words. Now a speech-to-
  background gap of 10-20 dB is a music bed: the threshold is the quietest 10% of the take plus a
  third of the way to speech, and only the gaps between transcript words are trimmed, never inside
  a word. `cut/scripts/test_media.py` (in CI): 4000 random span / frame rate / timescale / start
  offset combinations, real renders at 29.97, 25 and 60 fps with audio past the video and a late
  video start, and a synthetic music bed where no word loses a frame
- Evals load the plugin: every ai-editor eval case lists `plugins: ["../..",
  "../../../creator-teardown"]`, so `claude plugin eval` loads creator-teardown beside ai-editor
  and the dependency resolves (before, every ai-editor case ran without the plugin and scored 0).
  Run both suites from the repo root with `tests/run_evals.sh`; an optional CI job runs it when
  the repo has an `ANTHROPIC_API_KEY` secret. Headless eval runs have no AskUserQuestion tool, so
  the `tool_used: AskUserQuestion` graders are now `asks-and-waits` llm graders that pass on a
  question with choices, recommended first, that stops the turn. Eval runs have no shell, so
  each case runs as a dry run (`append_system_prompt`). Fixed on the way: `start` now routes a
  plain website to product-video even after "edit my video" (it asked what the link was), and
  product-video makes the animatic and asks Approve before a "just render it" on an unstamped
  plan. Graders for edit-like-creator and paste-tiktok-profile follow the `start` front door,
  and tear-down-handle names two creators, the case where the skill has a question to ask
- Drop in any link (backlog item 1): `start` routes every pasted link, @handle or file path before
  anything else, with no question about what it is. `lib/ai_editor/links.py` classifies offline
  (own footage to cut + style-edit, a creator to tear down, a long video or podcast to clips, a
  website or app store page to product-video, music to the rights question), reads a single
  video's length with yt-dlp (8 min and over goes to clips), groups several videos from one
  creator into one teardown, and orders the work (questions, creators, own footage, long videos,
  websites, music). One question in the question box only when a short video could be the
  user's own or a creator's. `links.py fetch` downloads the user's footage (yt-dlp, Google
  Drive, Dropbox dl=1, OneDrive, plain HTTP) into the edit folder with a plain sentence for a
  private link, a folder link, a web page instead of a file, or a file over 4 GB; iCloud links
  are explained (they open a page, not the file). Cookies only after a yes in the question box
  (exit 3). `links.py demo` checks 62 URL shapes; evals paste-website-link and
  paste-tiktok-profile
- Fresh install, reproducible (backlog item 1): Python packages install from one hashed lock for
  every OS (`plugins/ai-editor/requirements/requirements.lock`, `uv pip compile --universal`,
  Python 3.10+); the renderer installs with `npm ci` from its package-lock.json; the whisper
  (tiny, small), face and matting models are pinned by URL and sha256 in `lib/ai_editor/models.py`
  and checked on download. `setup.py bootstrap` installs everything and is safe to re-run (a second
  run downloads and changes nothing); `setup.py repair` puts the exact pinned set back. What got
  installed is recorded in `~/.ai-video-editor/env.json`; doctor prints FIX on drift from it and
  checks minimum Python 3.10, ffmpeg 4.4 and Node 20 with the exact fix command. CI installs from
  zero with the bootstrap on Mac, Windows (through `py`) and Linux, re-runs it, drifts a package and
  repairs it (tests/fresh_install.py), then runs smoke. setup.py demo covers the drift check
- Fixed: the transcribers (cut and creator-teardown) and clips ignored AI_EDITOR_HOME, so an
  install there downloaded the 500 MB model again into ~/.ai-video-editor
- Fixed: on Linux and Windows rapidocr pulled in opencv-python next to opencv-python-headless, two
  packages writing the same cv2 folder; the lock leaves opencv-python out
- Fixed: the face model came from opencv_zoo's moving main branch; whisper re-resolved the Hub's
  latest revision on every transcript; the renderer re-installed only when package.json changed,
  never when the lock did
- improve skill: collects suggestions, taste regressions, preview corrections and feedback issues, grouped, for fixes with a test each; docs/feedback-matrix.md maps every rule to its check and test
- taste: after a correction, ask this video / my style / would help everyone; everyone writes a scrubbed suggestion and can open a GitHub issue (taste.py suggest, issue)
- journey.py demo: a cursor cut by the frame edge fails and is hidden; empty ground counts as no product
- golden.py: the default look must carry no banned AI tell, planned (demo) and rendered (full run)
- check.py: a number on a built card that the speaker never says is a FAIL (check.py demo)
- record.mjs: create is on the deny list; tests/test_record.mjs proves the deny list and the blur (incl. the logged-in name) on a synthetic page
- product.py: story order checked (hook first, end last, result after action, payoff before end; make-before-discover warns); default length in gates.target_length (gates.py demo)
- product.py: music needs --rights, --file records a file's licence, plan refuses an own track with no recorded rights (gates.py demo)
- product.py: plan refuses without brief.json; render refuses a plan not stamped by product.py approve, or changed since (gates.py demo)
- check_plugins: every own SKILL.md must say AskUserQuestion; the key links in setup and the asking evals cannot be dropped
