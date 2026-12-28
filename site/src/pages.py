"""The words of the website. {name}, {price} and so on come from arsis/shop.json and arsis/brand.py."""

HOME = """
<header class="stage" id="stage"><canvas id="deck" aria-hidden="true"></canvas>
<div class="in">{nav}
<div class="first"><h1>The drop is always on pad&nbsp;4.</h1>
<p class="lead">{name} listens to your tracks and sets the same rekordbox hot cues on every one. No clear drop? It tells you.</p>
<div class="cta"><button class="btn main" id="own">Try your own song</button>{second}<button class="btn main" id="send" hidden>Send this to my computer</button></div>
<input type="file" id="fo" accept="audio/*,.aiff,.aif,.flac,.m4a" hidden>
<div class="unit"><div class="pads" id="pads" role="group" aria-label="Pads of the song"></div>
<div class="play"><button id="go" aria-label="Play the demo song"></button><p><b id="songname">First Pressing</b><span id="hint" role="status"></span></p></div></div></div></div>
<div class="strip"><canvas id="wave" tabindex="0" role="slider" aria-label="Position in the song" aria-valuemin="0" aria-valuemax="122" aria-valuenow="0"></canvas></div>
</header>
<main>
<section class="b light"><div class="in"><h2>Every song is different. Your pads aren’t.</h2>
<div class="songs">{songs}</div></div></section>

<section class="b" id="try"><div class="in split"><div><h2>Five songs into rekordbox, free.</h2>
<p class="lead">In this browser, on Mac or Windows. Your songs never leave your computer.</p></div>
<div><ol class="do">
<li><div><h3>Your rekordbox export</h3><p>File, Export Collection in xml format. Make a fresh one each time.</p><p id="xs" role="status"></p></div><button class="btn" id="b1">Choose the xml</button></li>
<li><div><h3>Songs from that collection</h3><p id="free"></p><p id="ys" role="status"></p></div><button class="btn" id="b2" disabled>Choose songs</button></li>
<li><div><h3>The file for rekordbox</h3><p>These songs with their pads, and every cue you set yourself.</p></div><button class="btn main" id="b3" disabled>Get the file</button></li></ol>
<input type="file" id="fx" accept=".xml" hidden><input type="file" id="fs" accept="audio/*,.aiff,.aif,.flac,.m4a" multiple hidden>
<div class="songs" id="mine" aria-live="polite"></div>
<div class="note" id="imp" hidden><h3>Now bring it into rekordbox</h3><ol><li>Back up first: File, Library, Backup Library. An import replaces the cues of the songs you select.</li><li>Preferences, Advanced, Database, rekordbox xml, Imported Library: choose the file you just got.</li><li>Open “rekordbox xml” in the left column, then the {name} playlist. Select the songs, right-click, Import To Collection.</li></ol></div>
<div class="note" id="more" hidden><h3>That was your five.</h3><p>The app does your whole library, for {price} once.</p><a class="btn main" href="#price">See the app</a></div></div></div></section>

<section class="b app" id="how"><div class="in"><h2>Your whole library, done for you.</h2>
<img class="shot" src="app.webp" width="1360" height="832" loading="lazy" alt="{name} with a song playing: its pads, its waveform and a list of tracks">
<dl><div><dt>Any layout</dt><dd>Choose what goes on each pad, once, for every song.</dd></div>
<div><dt>Your cues stay</dt><dd>Pads you set yourself are never replaced unless you change them here.</dd></div>
<div><dt>Nothing uploaded</dt><dd>The songs are analysed on your Mac.</dd></div></dl></div></section>

<section class="b light" id="price"><div class="in split"><div><h2>{price}, once.</h2>
<p class="lead">Every song you own, on up to {macs} Macs. No subscription, all updates to version {major}, 14 days to change your mind.</p></div>
<div class="buy">{soon}{download}{buy_main}</div></div></section>

<section class="b" id="questions"><div class="in split"><h2>Questions</h2><div class="ask">
<details><summary>What does the app need?</summary><p>A Mac with an Apple chip (M1 or newer), macOS 14 or later, and rekordbox. It reads mp3, wav, aiff, flac and m4a files.</p></details>
<details><summary>Does it work on Windows?</summary><p>The {web} free songs on this page do. The app for your whole library is only for Macs so far.</p></details>
<details><summary>How good is it?</summary><p>Best on dance music with a clear kick: house, tech house, trance, and remixes built for clubs. It gets some songs wrong, mostly ones where the beat never really leaves. Try the tracks you know best.</p></details>
<details><summary>Do streaming tracks work?</summary><p>No. It has to listen to the file, so it works with tracks you own or downloaded, not with Spotify, TIDAL or Beatport streaming.</p></details>
<details><summary>Doesn’t rekordbox do this already?</summary><p>rekordbox 7 can suggest cues by learning from ones you’ve set. {name} needs no examples and keeps one fixed layout.</p></details>
<details><summary>What does it change in rekordbox?</summary><p>The hot cues, and memory cues where each section starts. In the app you can turn the memory cues off, and it can fill in a missing key. Everything else about the track stays.</p></details>
<details><summary>Can it damage my library?</summary><p>It never touches the rekordbox database. It writes a separate file, and you import that yourself. An import does replace the cues of the tracks you select, so back up in rekordbox first.</p></details>
<details><summary>Is anything uploaded here?</summary><p>No. The page downloads the analysis and runs it on your computer. The first time that’s about 15 MB.</p></details>
</div></div></section></main>
"""

HELP = """
<main class="in text"><h1>Help</h1>
<h2>Open it for the first time</h2><p>Open the disk image and drag {name} into Applications. The first start takes a little longer, because macOS checks new apps once. If it asks to look into Desktop, Documents or Downloads, say yes: that’s how it finds your export.</p>
<h2>Set your first pads</h2><ol><li>In rekordbox, let your tracks be analysed so they have a beat grid.</li><li>Choose File, then Export Collection in xml format, and save it anywhere.</li><li>Open {name}, press Connect rekordbox, and pick your music folder.</li><li>Press Set my pads.</li></ol>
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
