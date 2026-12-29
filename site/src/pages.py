"""The words of the website. {name}, {price} and so on come from arsis/shop.json and arsis/brand.py."""

HOME = """
<header class="stage" id="stage"><canvas id="deck" aria-hidden="true"></canvas>
<div class="in">{nav}
<div class="first"><h1>Hot cues for your whole rekordbox library</h1>
<p class="lead">Fully customize your pads. {name} does the boring part and finds the intro, builds, drops and outro in your tracks for you.</p>
<div class="cta"><button class="btn main" id="own">Try it with a song</button>{second}<button class="btn main" id="send" hidden>Send this to my computer</button></div>
<input type="file" id="fo" accept="audio/*,.aiff,.aif,.flac,.m4a" hidden>
<div class="unit"><div class="pick" id="pick" role="group" aria-label="Demo song">{pick}</div><div class="pads" id="pads" role="group" aria-label="Hot cues"></div>
<div class="play"><button id="go" aria-label="Play the demo song"></button><p><b id="songname">{first}</b><span id="hint" role="status"></span></p></div></div></div></div>
<div class="strip"><canvas id="wave" tabindex="0" role="slider" aria-label="Position in the song" aria-valuemin="0" aria-valuemax="183" aria-valuenow="0"></canvas></div>
</header>
<main>
<section class="b"><div class="in"><h2>Drop 1 is on pad 4 in all three</h2><p>These songs were made for this page. The real test is one of yours.</p>
<div class="songs">{songs}</div></div></section>

<section class="b" id="try"><div class="in split"><div><h2>Try it on {web} of your own tracks</h2>
<p>Works in this browser on Mac and Windows. The tracks are read on your computer and don’t get uploaded.</p></div>
<div><ol class="do">
<li><div><h3>Export your collection</h3><p>In rekordbox: File, Export Collection in xml format. Make a new export each time, or cues you set since then get lost.</p><p id="xs" role="status"></p></div><button class="btn" id="b1">Choose the xml</button></li>
<li><div><h3>Add the tracks</h3><p id="free"></p><p id="ys" role="status"></p></div><button class="btn" id="b2" disabled>Choose tracks</button></li>
<li><div><h3>Get the file and import it</h3><p>Cues you set yourself are kept, and pads 6 and 7 stay free.</p></div><button class="btn main" id="b3" disabled>Get the file</button></li></ol>
<input type="file" id="fx" accept=".xml" hidden><input type="file" id="fs" accept="audio/*,.aiff,.aif,.flac,.m4a" multiple hidden>
<div class="songs" id="mine" aria-live="polite"></div>
<div class="note" id="imp" hidden><h3>Importing it into rekordbox</h3><ol><li>Back up first: File, Library, Backup Library. An import replaces the cues of the tracks you select.</li><li>Preferences, Advanced, Database, rekordbox xml, Imported Library: choose the file you just got.</li><li>Open “rekordbox xml” in the left column, then the {name} playlist. Select the tracks, right-click, Import To Collection.</li></ol></div>
<div class="note" id="more" hidden><h3>That’s all {web} free tracks</h3><p>The Mac app does the rest of your library. {more}</p><a class="btn main" href="#price">Buy the app</a></div></div></div></section>

<section class="b" id="how"><div class="in"><h2>The Mac app</h2>
<p>Pick a playlist or your whole collection and press Set my pads. It takes a few seconds per track. Pads 6 and 7 start out free for your own cues. You can change what goes on each pad, or fix a single track by hand.</p>
<img class="shot" src="app.webp" width="1360" height="832" loading="lazy" alt="{name} with a song playing: its pads, its waveform and a list of tracks"></div></section>

<section class="b" id="why"><div class="in split"><h2>Why I made it</h2>
<div><p>I play on a DDJ-FLX4 and wanted every track to have the same pads, so I don’t have to look at the screen. Setting them by hand on every track is boring, so I made something that does it.</p>
<p>It’s best on house and tech house. It gets some tracks wrong, mostly ones where the kick never really stops. If you find one, send it to me.</p></div></div></section>

<section class="b" id="price"><div class="in split"><div><h2>{offer}</h2>
<p>{then}Works on {macs} Macs, with all updates to version {major}. If you buy it and don’t like it, you get your money back within 14 days.</p><p>It needs a Mac with an M1 chip or newer, and rekordbox.</p></div>
<div class="buy">{soon}{download}{buy_main}</div></div></section>

<section class="b" id="questions"><div class="in split"><h2>Questions</h2><div class="ask">
<details><summary>What do I need for the app?</summary><p>A Mac with an M1 or newer, macOS 14 or later, and rekordbox. It reads mp3, wav, aiff, flac and m4a.</p></details>
<details><summary>Can I try it before I pay?</summary><p>Yes. {web} tracks here on this page, and the app does {free} songs before it needs a key.</p></details>
<details><summary>Why does my Mac ask me to confirm the app?</summary><p>Apple charges for checking apps, and this one hasn’t been through that. The first time, you press Open Anyway in System Settings, Privacy &amp; Security. The <a href="help.html">Help page</a> shows how.</p></details>
<details><summary>Is there a Windows app?</summary><p>No, but the {web} free tracks on this page work on Windows.</p></details>
<details><summary>Does it work with Spotify, TIDAL or Beatport streaming?</summary><p>No. It needs the audio file.</p></details>
<details><summary>rekordbox 7 already sets cues. Why this?</summary><p>rekordbox learns from cues you’ve already set. This doesn’t need any, and it always uses the same layout.</p></details>
<details><summary>What does it change in rekordbox?</summary><p>Hot cues, and memory cues where each part starts. The app can also fill in a missing key. You can turn the memory cues off in the app.</p></details>
<details><summary>Can it mess up my library?</summary><p>It doesn’t touch the rekordbox database. It makes a separate file that you import yourself. The import replaces the cues of the tracks you select, so back up first.</p></details>
</div></div></section></main>
"""

HELP = """
<main class="in text"><h1>Help</h1>
<h2>Open it for the first time</h2><p>Open the disk image and drag {name} into Applications. Open it. Your Mac will say it can’t check {name} for malware, because it hasn’t been through Apple’s paid check. Press Done, then go to System Settings, Privacy &amp; Security, scroll down and press Open Anyway. You only do this once. If it asks to look into Desktop, Documents or Downloads, say yes: that’s how it finds your export.</p>
<h2>Set your first pads</h2><ol><li>In rekordbox, let your tracks be analysed so they have a beat grid.</li><li>Choose File, then Export Collection in xml format, and save it anywhere.</li><li>Open {name}, press Connect rekordbox, and pick your music folder.</li><li>Press Set my pads.</li></ol>
<h2>Bring them into rekordbox</h2><ol><li>Back up first: File, Library, Backup Library.</li><li>Only the first time: Preferences, Advanced, Database, rekordbox xml, Imported Library. Browse to Music, then {name}, and choose {name}.xml.</li><li>Open “rekordbox xml” in the left column and press its refresh arrow. If you don’t see it, turn it on in Preferences, View, Layout.</li><li>Open the {name} playlist, select every track, right-click, Import To Collection.</li></ol>
<h2>A pad is in the wrong place</h2><p>Double-click the song and drag the pad’s marker, or pick another moment from the list. If the cues are all slightly off the beat, fix the beat grid in rekordbox and export again.</p>
<h2>A song got no pads</h2><p>It needs one steady tempo in 4/4 and has to be between 1 and 15 minutes long. The list says why each song was left out.</p>
<h2>Unlock it</h2><p>Your licence key is in the receipt email. Press the button that shows how many free songs are left, paste the key and press Unlock. You need the internet for that moment, not afterwards.</p>
<h2>Still stuck?</h2><p>{contact}</p></main>
"""

TERMS = """
<main class="in text"><h1>Terms and refunds</h1><p>Last changed on {date}.</p>
<h2>What you buy</h2><p>A licence to use {name}, version {major}, for yourself on up to {macs} Macs you own or use, including when you’re paid to DJ. A free copy works on one Mac. It doesn’t run out. Please don’t share your key, resell it, or remove the licence check. A key that gets passed around can be switched off. The app stays the property of {seller}.</p>
<h2>Refunds</h2><p>Write within 14 days of buying and you get your money back, no reason needed. The key stops working within about a month. Rights the law gives you in your country stay as they are.</p>
<h2>Who takes the payment</h2><p>Gumroad sells the licence, takes the payment and adds sales tax where it’s due. Its own terms cover the payment.</p>
<h2>What we can and can’t promise</h2><p>{name} makes suggestions, and some will be wrong. Check your cues before you play them out, and back up your rekordbox library before every import. The app is provided as it is. As far as the law allows, {seller} isn’t liable for lost data, lost work or a gig that went wrong, and never for more than you paid.</p>
<h2>A new Mac</h2><p>If you’ve used up your {macs} Macs, write to us and we’ll free one up.</p>
<h2>Other people’s work</h2><p>rekordbox is a trademark of AlphaTheta Corporation. {name} is an independent app and isn’t made, checked or endorsed by them. The open-source parts inside the app, with their licences, are listed in CREDITS.txt inside it.</p>
<h2>Questions</h2><p>{contact}</p></main>
"""

PRIVACY = """
<main class="in text"><h1>Privacy</h1><p>Last changed on {date}.</p>
<h2>In the app</h2><p>Your music, your rekordbox export and your cues stay on your Mac. The app sends nothing about them to anyone. There’s no account and no usage tracking.</p>
<p>It goes online for two things only:</p><ul><li>Your licence key is checked with Gumroad when you unlock the app, and about once a month after that. Gumroad sees the key, the app’s version and your internet address.</li><li>About once a day it asks this website which version is the newest. That request carries the app’s version and your internet address, like any visit to a website.</li></ul>
<h2>When you buy</h2><p>Gumroad handles the payment and keeps your order. We see your email address, country and what you bought, so we can help you and give refunds. We don’t see your card.</p>
<h2>On this website</h2>{list_note}<p>The songs and the rekordbox export you open here are read by your browser and never sent to us. Which songs you’ve done is remembered in your browser only. We count how often a song is analysed and a file is made, without names or anything about you. The analysis itself is loaded from jsDelivr, which sees your internet address like any website.</p><p>No cookies and no trackers. The company that hosts the site may keep ordinary access logs for a short time.</p>
<h2>When you write to us</h2><p>We keep your email for as long as it takes to help you. Ask, and we delete it.</p>
<h2>Who we are</h2><p>{seller}. {contact}</p></main>
"""
