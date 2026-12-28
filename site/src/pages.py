"""The words of the website. {name}, {price} and so on come from arsis/shop.json and arsis/brand.py."""

HOME = """
<header class="stage"><div class="glow" aria-hidden="true"><i></i><i></i></div>
<div class="in">{nav}
<div class="first"><div><h1>The drop is always on pad 4.</h1>
<p class="lead">{name} listens to your tracks and sets the same rekordbox hot cues on every one. Your hands learn the pads once. If a song has no clear drop, it tells you.</p>
<div class="cta"><button class="btn main" id="own">Try your own song</button>{second}<button class="btn main" id="send" hidden>Send this to my computer</button></div>
<input type="file" id="fo" accept="audio/*,.aiff,.aif,.flac,.m4a" hidden>
<p class="small">{note}</p></div>
<div><div class="box"><div class="pads" id="pads" role="group" aria-label="Pads of the demo song"></div>
<div class="play"><button id="go" aria-label="Play the demo song"></button><p id="hint" role="status"></p></div></div></div></div></div>
<div class="deck"><div class="disc" id="disc" aria-hidden="true"><canvas id="rings"></canvas><div class="spin" id="spin"><div class="dust"></div><div class="lab"><b id="songname">First Pressing</b><i id="songinfo">126 BPM, made for this page</i></div></div><div class="shine"></div></div></div>
<div class="strip"><canvas id="wave" tabindex="0" role="slider" aria-label="Position in the demo song" aria-valuemin="0" aria-valuemax="122" aria-valuenow="0"></canvas></div>
</header>
<main>
<section class="b"><div class="in"><h2>Three songs, one place for the drop</h2>
<p class="lead" style="margin-top:24px">Every song is built differently, so its drop comes at a different time. {name} finds it and puts it under the same finger.</p>
<div class="songs">{songs}</div></div></section>

<section class="b" id="try" style="padding-top:0"><div class="in"><h2>Take {web} songs into rekordbox, free</h2>
<p class="lead" style="margin-top:24px">Right here, on a Mac or a Windows computer. There’s nothing to install, and your songs never leave it.</p>
<ol class="do">
<li><div><h3>Open your rekordbox export</h3><p>In rekordbox: File, Export Collection in xml format. Make a fresh one each time, so your latest cues are in it.</p><p id="xs" role="status"></p></div><button class="btn" id="b1">Choose the xml</button></li>
<li><div><h3>Add songs from that collection</h3><p id="free"></p><p id="ys" role="status"></p></div><button class="btn" id="b2" disabled>Choose songs</button></li>
<li><div><h3>Get the file for rekordbox</h3><p>It holds these songs with their pads, and every cue you set yourself.</p></div><button class="btn main" id="b3" disabled>Get the file</button></li></ol>
<input type="file" id="fx" accept=".xml" hidden><input type="file" id="fs" accept="audio/*,.aiff,.aif,.flac,.m4a" multiple hidden>
<div class="songs" id="mine" aria-live="polite"></div>
<div class="note" id="imp" hidden><h3>Now bring it into rekordbox</h3><ol><li>Back up first: File, Library, Backup Library. An import replaces the cues of the songs you select.</li><li>Preferences, Advanced, Database, rekordbox xml, Imported Library: choose the file you just got.</li><li>Open “rekordbox xml” in the left column, then the {name} playlist. Select the songs, right-click, Import To Collection.</li></ol></div>
<div class="note" id="more" hidden><h3>Want the rest of your library?</h3><p>Every song you own, for {price} once.</p><a class="btn main" href="#price">See what you get</a></div></div></section>

<section class="b" id="how" style="padding-top:0"><div class="in"><h2>The app does your whole library</h2>
<div class="how"><ol class="steps">
<li><div><h3>Export from rekordbox</h3><p>File, Export Collection in xml format. {name} finds the file by itself. Do it again when you add tracks.</p></div></li>
<li><div><h3>Set your pads</h3><p>It takes a few seconds a song. When it isn’t sure about one, it says so, and you give that one a listen.</p></div></li>
<li><div><h3>Import them back</h3><p>Your cues, colours and names are on the pads the next time you load the track on your controller. For CDJs, export to USB as usual.</p></div></li></ol>
<img class="shot" src="app.webp" width="1360" height="832" loading="lazy" alt="{name} with a song playing: its pads, its waveform and a list of tracks"></div></div></section>

<section class="b yours"><div class="in"><h2>Change any pad</h2>
<div class="pair"><img class="shot" src="song.webp" width="1120" height="662" loading="lazy" alt="The window for one song, where each pad can be moved">
<dl><div><dt>Choose what goes where</dt><dd><p>Drops on the right, or everything in playing order. Eight pads, any arrangement, for your whole library.</p></dd></div>
<div><dt>Move any pad</dt><dd><p>Tap it to hear it, drag it along the song, nudge it by a beat, or leave it empty.</p></dd></div>
<div><dt>Your own cues are safe</dt><dd><p>Pads you set yourself in rekordbox stay as they are, unless you change them here.</p></dd></div>
<div><dt>Your music stays on your Mac</dt><dd><p>The songs are analysed right there. No audio is uploaded, ever.</p></dd></div></dl></div></div></section>

<section class="b" id="price"><div class="in"><h2>Pay once, when you’re convinced</h2>{soon}
<div class="price"><div class="plan"><h3>Try it</h3><strong>Free</strong><ul><li>{web} songs into rekordbox</li><li>In this browser, on Mac or Windows</li><li>Nothing to install, no account</li></ul><a class="btn" href="#try">Try it now</a></div>
<div class="plan go"><h3>Every song you own</h3><strong>{price}</strong><ul><li>One payment, no subscription</li><li>On up to {macs} Macs</li><li>All updates to version {major}</li><li>14 days to change your mind</li></ul>{buy_main}</div></div></div></section>

<section class="b" id="questions" style="padding-top:0"><div class="in"><h2>Good to know</h2><div class="ask">
<details><summary>What does it work with?</summary><p>A Mac with an Apple chip (M1 or newer) on macOS 14 or later, and rekordbox. It’s tested with rekordbox 7. It reads mp3, wav, aiff, flac and m4a files.</p></details>
<details><summary>Can it do my Spotify, TIDAL or Beatport streaming tracks?</summary><p>No. It has to listen to the file, and streaming tracks aren’t files on your Mac. Tracks you own or downloaded work.</p></details>
<details><summary>How good is it?</summary><p>Best on dance music with a clear kick: house, tech house, trance, and remixes built for clubs. It gets some songs wrong, mostly ones where the beat never really leaves. That’s why you can try it first, on the tracks you know best.</p></details>
<details><summary>Doesn’t rekordbox do this already?</summary><p>rekordbox 7 can suggest cues by learning from ones you’ve set. {name} needs no examples and keeps one fixed layout.</p></details>
<details><summary>What does it change in rekordbox?</summary><p>The hot cues, and memory cues where each section starts. You can turn the memory cues off. If a song has no key in rekordbox yet, it can add that too. Everything else about the track stays.</p></details>
<details><summary>Can it damage my library?</summary><p>It never touches the rekordbox database. It writes a separate file, and you import that yourself. An import does replace the cues of the tracks you select, so make a backup in rekordbox first. The app reminds you.</p></details>
<details><summary>Does it work on Windows?</summary><p>The {web} free songs on this page do. The app for your whole library is only for Macs so far.</p></details>
<details><summary>Do my songs get uploaded here?</summary><p>No. The page downloads the analysis and runs it on your computer. The first time that’s about 15 MB.</p></details>
</div></div></section></main>
"""

HELP = """
<main class="in text"><h1>Help</h1>
<h2>Open it for the first time</h2><p>Open the disk image and drag {name} into Applications. The first start takes a little longer, because macOS checks new apps once. If it asks to look into Desktop, Documents or Downloads, say yes: that’s how it finds your export.</p>
<h2>Set your first pads</h2><ol><li>In rekordbox, let your tracks be analysed so they have a beat grid.</li><li>Choose File, then Export Collection in xml format, and save it anywhere.</li><li>Open {name}, press Connect rekordbox, and pick your music folder.</li><li>Press Set pads.</li></ol>
<h2>Bring them into rekordbox</h2><ol><li>Back up first: File, Library, Backup Library.</li><li>Only the first time: Preferences, Advanced, Database, rekordbox xml, Imported Library. Browse to Music, then {name}, and choose {name}.xml.</li><li>Open “rekordbox xml” in the left column and press its refresh arrow. If you don’t see it, turn it on in Preferences, View, Layout.</li><li>Open the {name} playlist, select every track, right-click, Import To Collection.</li></ol>
<h2>A pad is in the wrong place</h2><p>Double-click the song and drag the pad’s marker, or pick another moment from the list. If the cues are all slightly off the beat, fix the beat grid in rekordbox and export again.</p>
<h2>A song got no pads</h2><p>It needs one steady tempo in 4/4 and has to be between 1 and 15 minutes long. The list says why each song was left out.</p>
<h2>Unlock it</h2><p>Your licence key is in the receipt email. Press the button that shows how many free songs are left, paste the key and press Unlock. You need the internet for that moment, not afterwards.</p>
<h2>Still stuck?</h2><p>{contact}</p></main>
"""

TERMS = """
<main class="in text"><h1>Terms and refunds</h1><p>Last changed on {date}.</p>
<h2>What you buy</h2><p>A licence to use {name}, version {major}, for yourself on up to {macs} Macs you own or use, including when you’re paid to DJ. It doesn’t run out. Please don’t share your key, resell it, or remove the licence check. The app stays the property of {seller}.</p>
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
