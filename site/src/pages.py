"""The words of the website. {name}, {price} and so on come from arsis/shop.json and arsis/brand.py."""

HOME = """
<header class="stage" id="stage"><canvas id="deck" aria-hidden="true"></canvas>
<div class="in">{nav}
<div class="first"><h1>Hot cues for your whole library</h1>
<p class="lead">Fully customize your pads. {name} does the boring part and finds the intro, builds, drops and outro in your tracks for you. For rekordbox and Serato.</p>
<div class="cta"><button class="btn main" id="own">Try it with a song</button>{second}<button class="btn main" id="send" hidden>Send this to my computer</button></div>
<input type="file" id="fo" accept="audio/*,.aiff,.aif,.flac,.m4a" hidden>
<div class="unit"><div class="pick" id="pick" role="group" aria-label="Demo song">{pick}</div><div class="pads" id="pads" role="group" aria-label="Hot cues"></div>
<div class="play"><button id="go" aria-label="Play the demo song"></button><p><b id="songname">{first}</b><span id="hint" role="status"></span></p></div></div></div></div>
<div class="strip"><canvas id="wave" tabindex="0" role="slider" aria-label="Position in the song" aria-valuemin="0" aria-valuemax="183" aria-valuenow="0"></canvas></div>
</header>
<main>
<section class="b" id="try"><div class="in split"><div><h2>Try it on {web} of your own tracks</h2>
<p>Works in this browser on Mac and Windows. The tracks are read on your computer and don’t get uploaded.</p></div>
<div><ol class="do">
<li><div><h3>Export your collection</h3><p>In rekordbox: File, Export Collection in xml format. Make a new export each time, or cues you set since then get lost.</p><p id="xs" role="status"></p></div><button class="btn" id="b1">Choose the xml</button></li>
<li><div><h3>Add the tracks</h3><p id="free"></p><p id="ys" role="status"></p></div><button class="btn" id="b2" disabled>Choose tracks</button></li>
<li><div><h3>Get the file and import it</h3><p>Cues you set yourself are kept, and pads 6 and 7 stay free.</p></div><button class="btn main" id="b3" disabled>Get the file</button></li></ol>
<input type="file" id="fx" accept=".xml" hidden><input type="file" id="fs" accept="audio/*,.aiff,.aif,.flac,.m4a" multiple hidden>
<div class="songs" id="mine" aria-live="polite"></div>
<div class="note" id="imp" hidden><h3>Importing it into rekordbox</h3><ol><li>Back up first: File, Library, Backup Library. An import replaces the cues of the tracks you select.</li><li>Preferences, Advanced, Database, rekordbox xml, Imported Library: choose the file you just got.</li><li>Open “rekordbox xml” in the left column, then the {name} playlist. Select the tracks, right-click, Import To Collection.</li></ol></div>
<div class="note" id="more" hidden><h3>That’s all {web} free tracks</h3><p>The Mac app does the rest of your library. It’s {price}, once.</p><a class="btn main" href="#price">Buy the app</a></div></div></div></section>

<section class="b" id="how"><div class="in"><h2>See it work</h2>
<div class="reel"><div class="tabs" role="group" aria-label="Pick a video">
<button data-v="pads" aria-pressed="true"><b>Set your pads</b><span>Every song in your library, a few seconds each. Yours to change.</span></button>
<button data-v="learn" aria-pressed="false"><b>Learn on your own songs</b><span>30 lessons. You press, it listens and says how far off you were.</span></button>
<button data-v="set" aria-pressed="false"><b>Build a set</b><span>Say what you’re playing. It picks from songs you own.</span></button>
<button data-v="gear" aria-pressed="false"><b>On your gear</b><span>Choose what goes on each pad, on the kind of gear you play.</span></button></div>
<video id="reel" src="pads.mp4" poster="pads.webp" width="1440" height="900" muted playsinline preload="none" aria-label="{name} on a Mac. No sound."></video></div>
<p class="under">Recorded in {name}, with demo songs. The waiting is sped up.</p></div></section>

<section class="b" id="learn"><div class="in split"><div><h2>Learn to DJ on your own songs</h2></div><div class="ask0"><p>Most courses are videos you watch. Here you play. {name} knows where every beat and every drop in your songs is, so it can tell you that you were half a beat late.</p>
<p>It starts at finding the first beat and ends at your first club booth: beatmatching by ear, clean mixes, loops, drop swaps, picking the next song, keeping a floor full. Each lesson has 25 exercises, most of them on your own songs.</p></div></div></section>

<section class="b" id="price"><div class="in"><h2>Pay once. Every song, for good.</h2>
<div class="plans"><div><h3>Free</h3><p class="amt">$0</p><ul><li>Pads on {free} songs</li><li>The first 5 lessons</li><li>Library check: fake lossless files, doubles, missing songs</li></ul></div>
<div><h3>{name}</h3><p class="amt">{price}</p><ul><li>Pads on every song, no limit</li><li>Playlists and sets</li><li>rekordbox and Serato</li></ul></div>
<div><h3>{name} + Learn</h3><p class="amt">{price_learn}</p><ul><li>Everything in {name}</li><li>All 30 lessons, 750 exercises</li></ul></div></div>
<div class="buy">{buy}</div><p class="small">No subscription. Works on {macs} Macs, with all updates to version {major}. 14-day money-back guarantee. It needs a Mac with an M1 chip or newer.</p></div></section>

<section class="b" id="questions"><div class="in split"><h2>Frequently asked questions</h2><div class="ask">
<details name="faq"><summary>What are the system requirements?</summary><p>A Mac with an M1 chip or newer, macOS 14 or later, and rekordbox or Serato. {name} reads mp3, wav, aiff, flac and m4a files. With Serato, wav files are left out for now.</p></details>
<details name="faq"><summary>Is there a Windows version?</summary><p>Not at the moment. The free trial on this page runs in the browser and works on Windows.</p></details>
<details name="faq"><summary>Can I try {name} before buying?</summary><p>Yes. You can process {web} of your own tracks on this page and import the result into rekordbox.</p></details>
<details name="faq"><summary>How accurate is it?</summary><p>{name} performs best on house and tech house. Tracks whose kick never fully drops out are the most likely to need a correction, and any pad can be adjusted by hand in the app. The demo songs were made for this page, so your own tracks are the best test.</p></details>
<details name="faq"><summary>How is this different from rekordbox’s own cue feature?</summary><p>rekordbox learns from cues you have already set. {name} needs none, and puts the same parts on the same pads in every track.</p></details>
<details name="faq"><summary>Is my library safe?</summary><p>With rekordbox, {name} reads your library and never writes to it. It makes a separate file that you import yourself. Importing replaces the cues on the tracks you select, so make a backup first.</p><p>Serato keeps hot cues inside the song files, so there {name} writes them into your songs when you press Send. The sound isn’t touched, what was there before is saved first, and one button puts it back.</p></details>
<details name="faq"><summary>Do I need to know anything to start with Learn?</summary><p>No. It starts with tapping along to the beat. You need songs on your Mac and headphones, no gear. Each lesson also says how to do it on a controller and on club players.</p></details>
<details name="faq"><summary>What does it change in rekordbox?</summary><p>Hot cues, and memory cues at the start of each section. It can also fill in a missing key. Memory cues can be turned off.</p></details>
<details name="faq"><summary>How does it choose the songs for a set?</summary><p>By genre, key, tempo and how much energy it hears in each song. It works on your Mac by fixed rules, so it understands length, genre, tempo, artists and mood, but not everything you could type. It says which words it didn’t use. You can also choose from lists instead of typing. Genres are the ones you give your songs in {name}, or the tags in rekordbox if most of your songs have one.</p></details>
<details name="faq"><summary>Does it work with streaming tracks?</summary><p>No. {name} analyses audio files, so tracks from Spotify, TIDAL or Beatport streaming are not supported.</p></details>
<details name="faq"><summary>Why does macOS ask me to confirm the app?</summary><p>{name} is not yet notarised by Apple. The first time you open it, macOS asks you to allow it in System Settings, under Privacy &amp; Security. The <a href="help.html">Help page</a> has the steps.</p></details>
<details name="faq"><summary>What is the refund policy?</summary><p>If {name} isn’t right for you, write to us within 14 days of buying for a full refund.</p></details>
</div></div></section></main>
"""

HELP = """
<main class="in text"><h1>Help</h1>
<h2>Open it for the first time</h2><p>Open the disk image and drag {name} into Applications. Open it. Your Mac will say it can’t check {name} for malware, because it hasn’t been through Apple’s paid check. Press Done, then go to System Settings, Privacy &amp; Security, scroll down and press Open Anyway. You only do this once. If it asks to look into Desktop, Documents or Downloads, say yes: that’s how it finds your export.</p>
<h2>Set your first pads</h2><ol><li>In rekordbox, let your tracks be analysed so they have a beat grid.</li><li>Open {name}, press Connect my library, and pick your music folder.</li><li>Press Set my pads.</li></ol>
<h2>Bring them into rekordbox</h2><ol><li>Back up first: File, Library, Backup Library.</li><li>Only the first time: Preferences, Advanced, Database, rekordbox xml, Imported Library. Browse to Music, then {name}, and choose {name}.xml.</li><li>Open “rekordbox xml” in the left column and press its refresh arrow. If you don’t see it, turn it on in Preferences, View, Layout.</li><li>Open the {name} playlist, select every track, right-click, Import To Collection.</li></ol>
<h2>Bring them into Serato</h2><ol><li>Let Serato analyse your tracks first, so they have a beat grid.</li><li>Close Serato.</li><li>In {name}, press Send to Serato. The hot cues go into the song files, where Serato keeps them.</li><li>Open Serato and load a song.</li></ol><p>To take it back, open Settings and press Put back.</p>
<h2>Go back to how rekordbox was</h2><p>{name} saves your cues, grids and playlists before every import. Open Settings, press Go back, pick a day and import that file. Hot cues on the second bank (I to P) aren’t in it, so make rekordbox’s own backup too.</p>
<h2>A pad is in the wrong place</h2><p>Double-click the song and drag the pad’s marker, or pick another moment from the list. If the cues are all slightly off the beat, fix the beat grid in rekordbox or Serato and set the pads again.</p>
<h2>A song got no pads</h2><p>It needs one steady tempo in 4/4 and has to be between 1 and 15 minutes long. The list says why each song was left out.</p>
<h2>Unlock it</h2><p>Your licence key is in the receipt email. Press the button that shows how many free songs are left, paste the key and press Unlock. You need the internet for that moment, not afterwards.</p>
<h2>Still stuck?</h2><p>{contact}</p></main>
"""

TERMS = """
<main class="in text"><h1>Terms and refunds</h1><p>Last changed on {date}.</p>
<h2>What you buy</h2><p>A licence to use {name}, version {major}, for yourself on up to {macs} Macs you own or use, including when you’re paid to DJ. A free copy works on one Mac. It doesn’t run out. Please don’t share your key, resell it, or remove the licence check. A key that gets passed around can be switched off. The app stays the property of {seller}.</p>
<h2>Refunds</h2><p>Write within 14 days of buying and you get your money back, no reason needed. The key stops working within about a month. Rights the law gives you in your country stay as they are.</p>
<h2>Who takes the payment</h2><p>Gumroad sells the licence, takes the payment and adds sales tax where it’s due. Its own terms cover the payment.</p>
<h2>What we can and can’t promise</h2><p>{name} makes suggestions, and some will be wrong. Check your cues before you play them out, and back up your library before you change it. With Serato, {name} writes hot cues into your music files, so keep a copy of music you can’t get again. The app is provided as it is. As far as the law allows, {seller} isn’t liable for lost data, lost work or a gig that went wrong, and never for more than you paid.</p>
<h2>A new Mac</h2><p>If you’ve used up your {macs} Macs, write to us and we’ll free one up.</p>
<h2>Other people’s work</h2><p>rekordbox is a trademark of AlphaTheta Corporation, and Serato is a trademark of Serato Limited. {name} is an independent app and isn’t made, checked or endorsed by either of them. The open-source parts inside the app, with their licences, are listed in CREDITS.txt inside it.</p>
<h2>Questions</h2><p>{contact}</p></main>
"""

PRIVACY = """
<main class="in text"><h1>Privacy</h1><p>Last changed on {date}.</p>
<h2>In the app</h2><p>Your music, your rekordbox export and your cues stay on your Mac. The app sends nothing about them to anyone. There’s no account and no usage tracking.</p>
<p>It goes online for two things only:</p><ul><li>Your licence key is checked with Gumroad when you unlock the app, and about once a month after that (once a week for a free key). Gumroad sees the key, the app’s version and your internet address.</li><li>About once a day it asks this website which version is the newest. That request carries the app’s version and your internet address, like any visit to a website.</li></ul>
<h2>When you buy</h2><p>Gumroad handles the payment and keeps your order. We see your email address, country and what you bought, so we can help you and give refunds. We don’t see your card.</p>
<h2>On this website</h2><p>The songs and the rekordbox export you open here are read by your browser and never sent to us. Which songs you’ve done is remembered in your browser only. We count how often a song is analysed, a file is made and the Buy button is pressed, without names or anything about you. The analysis itself is loaded from jsDelivr, which sees your internet address like any website.</p><p>No cookies and no trackers. The company that hosts the site may keep ordinary access logs for a short time.</p>
<h2>When you write to us</h2><p>We keep your email for as long as it takes to help you. Ask, and we delete it.</p>
<h2>Who we are</h2><p>{seller}. {contact}</p></main>
"""
