# Launch

## Now: find out if anyone wants it ($0)

1. **Name first.** ARSIS is a live trademark (checked 28 December 2026, renewed in March 2024). Rename before anyone gets a copy.
2. **Test it yourself.** `Build Arsis.command`, 10 songs by ear, one real import into rekordbox.
3. **Make the free copy.** Double-click `Make early copy.command`. It ends with `dist/Arsis-1.3.2-early.dmg`. Every song is unlocked.
4. **Try that file on another Mac.** Yours trusts it already, so your own Mac proves nothing. Send it to a friend and watch.
5. **Upload it** to a public GitHub repository, under Releases. Free, and GitHub counts the downloads.
6. **Post the video.** The last line, spoken and on screen:
   > Comment PADS and I'll send it to you. Free for the first 50. Mac and rekordbox.
7. **Answer by hand.** Ask before you send, so you don't waste a free copy on a Windows user.

**First DM**
> Hey, thanks for the comment! Quick check: are you on a Mac with an M1 or newer, and do you use rekordbox?

**If yes**
> Here it is: [link]. It's free for you, for good. macOS will warn you the first time, because I haven't paid for Apple's check
> yet. The steps are in "Read me first". Back up rekordbox before you import. Tell me one song it gets wrong?

**If no**
> It's only for Mac and rekordbox right now. What do you use? If enough people ask, I'll look at it.

**Three days later**
> Did you get it running? Be honest: if it wasn't free, would you have paid $29?

Keep a list: name, what they use, sent, got it running, used it again, would pay.

### What counts as demand

Comments are cheap, because the thing is free. Look at these instead (the numbers are my guesses):

- **Good:** 25 of 50 get it running and 10 use it a second time without being asked.
- **The real test:** when the 50 are gone, the next video says "$29". You can sell it on Gumroad without Apple's check, as long as
  the page says so. Four sales are $97.84, five are $122.30. **Pay Apple the $99 after the fifth sale.**
- **Stop or change it:** three different videos and fewer than 50 people with a Mac and rekordbox ask for it.

The rest of this page is for after that.

Everything here is ready. These are the steps only you can do, in order.

## Your steps

If you're under 18, a parent has to own the Apple account, and Gumroad needs their permission and their details
for payouts. Sort that out with them first, including who reports the income.

1. **Check the pads (1 hour).** 10 songs you know, then import 1 into rekordbox and try it on the FLX4.
2. **Apple Developer account ($99 a year).** developer.apple.com/programs. Without it, Macs warn people before
   opening the app, and most won't. This is the only thing you have to pay for before the first sale.
   Then in Xcode or on their site, make a "Developer ID Application" certificate, and once in Terminal:
   `xcrun notarytool store-credentials arsis`
3. **A support email address.** A new free one, not your private one.
4. **Gumroad (free).** gumroad.com, New product, Digital product.
   - Name, price ($29) and text: copy them from "Gumroad page" below. Pictures: `gumroad-cover.png`, `gumroad-thumbnail.png`.
   - Content: add a **License key** block. Open it and copy the **product ID**.
   - Also add a line with the download link, so buyers find the app again.
5. **Website address (about $10 to $15 a year, or free).** A free address from the host works to start.
6. **Fill in `arsis/shop.json`**: site, buy_url (Gumroad link), gumroad_product_id, support_email, seller (the name that
   sells it), download_url (from step 8). Or send me the values and I fill them in. None of them is a password.
7. **Make the download.** Double-click `Release Arsis.command`. It ends with `dist/Arsis-1.3.2.dmg`.
8. **Put the download online.** A public GitHub repository with only a README, then Releases, attach the .dmg. Free.
   Its link is download_url.
9. **Put the website online.** Run `python3 site/build.py`, then drag the folder `site/public` onto app.netlify.com/drop.
10. **Buy it yourself.** Make a 100% off code, buy it, unlock the app with the key on a second Mac or a friend's.
    Then ask 3 DJ friends to install it from the website while you watch and say nothing.

## The money

$29 a sale. Gumroad takes 10% + $0.50 and card fees of about 2.9% + $0.30, so you keep about **$24.46**.
$5,000 is about **205 sales**. If 1 in 30 people who try it buys, that takes about 6,100 downloads. That "1 in 30" is
my guess, not a fact. After the first 300 downloads you'll know the real number.

Why $29: KimiCue, the closest one, sells for about $30 (whop.com, December 2026) and only runs on Windows. Mixed In Key costs $58 and does much more.

- Don't discount in the first month. You can lower a price later, but you can't easily raise it.
- If many people try it and few buy, the free 20 may be too generous. Change `free_songs` to 10.
- If few people try it, the price isn't the problem. The videos are.

## Videos (this is the part that sells it)

Show hands and pads. No face, as you wanted. Under 25 seconds, the drop in the first 3.

1. **Never looked at the screen.** Laptop screen covered with a towel. You hit pad 4 on five songs in a row, the drop every
   time. Text: "I haven't looked at the screen once." Last shot: the app.
2. **Before and after.** Left: setting 8 cues by hand on one song, clock running. Right: the app doing 38 songs on the same clock.
3. **Send me a song.** People comment a track. You run it on camera and show where the pads land, also when it's wrong.
   This can be a series, and it makes people trust it.
4. **The record.** Only the app: a song starts, the record rises, the colours change, the drop hits. For the look.
5. **Why I built it.** Pads only, your voice: "I just started DJing and prep was killing me, so I wrote an app."

Use songs you're allowed to use in posts, or the platform's own music library.

## Posts

**Reddit, r/DJs, r/Beatmatch, r/rekordbox** (read each one's rule on self-promotion first, and post in the weekly thread if it has one)

> I got tired of setting the same hot cues by hand, so I made a Mac app that does it
>
> It listens to your tracks, finds the intro, builds, drops and outro, and puts them on the same pads on every song.
> Drop 1 is always pad 4. You import the result into rekordbox yourself, it never touches the database, and cues
> you've set stay.
>
> It's best on house, tech house and club remixes. It gets some songs wrong, mostly ones where the beat never leaves.
> 20 songs are free, no account. I'd really like to hear which tracks it messes up.

**Instagram and TikTok bio:** Same pads on every song. Mac app for rekordbox. 20 songs free.

**Digital DJ Tips, DJ TechTools, YouTube channels that review DJ software** (one personal mail each)

> Subject: A Mac app that puts the drop on pad 4 of every track
>
> Hi [name], I watched your video on [the one you really watched]. I'm a student and a new DJ, and I built Arsis: it sets the
> same rekordbox hot cues on every track, so your hands learn the pads once. Here's a 20-second clip: [link].
>
> Would you like a free licence to try it on your own library? No strings. If it's bad on your music, I'd like to
> know that too.

**DJs you admire:** the same idea in three lines, written for that one person. Never the same text to a list. If someone gets
a free licence and posts about it, ask them to say it was free. US rules require that.

## Gumroad page

**Title:** Arsis: the same hot cues on every track

**Text:**

> Arsis is a Mac app for rekordbox DJs. It listens to your tracks, finds the intro, builds, drops and outro, and
> puts them on the same pads on every song.
>
> - The drop is always on pad 4, or wherever you want it
> - Change any pad, on every song or just one
> - Cues you set yourself stay
> - Runs on your Mac, your music is never uploaded
> - One payment, up to 3 Macs, all updates to version 1
>
> Try 20 songs free first: [website]
>
> You need a Mac with an Apple chip, macOS 14 or later, and rekordbox. It works on files you own, not on streaming tracks.
> 14 days to change your mind.

## Answers for support mails

- **"The cues are a bit off the beat."** The beat grid in rekordbox is off. Fix it there, export again, run the song again.
- **"Nothing shows up in rekordbox."** Preferences, Advanced, Database, rekordbox xml, Imported Library: it has to point to Music,
  Arsis, Arsis.xml. Then press the refresh arrow next to "rekordbox xml".
- **"My key doesn't work."** Copy it from the receipt again. If it says it's used on 3 Macs, lower the count in Gumroad (Sales, the
  customer, License key).
- **"I want my money back."** Give it back in Gumroad the same day. The key stops by itself.

## Every update after launch

Raise VERSION in `arsis/brand.py`, run `Release Arsis.command`, upload the new .dmg, change download_url, run `site/build.py`,
upload the site. The app tells people that a new version is out.
