# Launch

## Now: find out if anyone wants it ($0)

The browser version is the way in: no download, no Apple warning, and it works on Windows. The Mac app is what you sell.

1. **Make a Google account for Arsis.** Its address goes into `arsis/shop.json` as `support_email`. The one in there now
   (hello@arsis.example) is made up and reaches nobody.
2. **Put the website online.** Free account at netlify.com, then drag the folder `site/public` onto the page. In the project,
   open Forms and press "Enable form detection", then drag the folder in once more. Send yourself a test sign-up. If it
   doesn't arrive under Forms, tell me before you post anything.
3. **Make the Instagram page.** Bio and picture below. Post three videos before you judge anything.
4. **Gumroad, for the 50 free copies.** See "The 50 free copies". Until that is done the website collects emails, and
   you owe those people a copy.

**Bio**
> Same pads on every song.
> Hot cues for rekordbox, set for you.
> Try it in your browser, free. [link]

**Last line of every video**
> Comment PADS and I'll send you the link. It's free to try.

**DM (you send it by hand, only to people who commented)**
> Hey, here it is: [link]. Open it on the computer with your music, drop in a song and press 4. Tell me one it gets wrong?

**A week later, to people who used it**
> It's $29 once for new people now. Would you have paid that? What would it need first?

### The 50 free copies, so that 50 stays 50

One link that unlocks everything would be on every DJ Discord in a day. So everybody gets a key of their own:

1. On Gumroad make the product ($29) with a **License key** block (steps below), and put the app's download link in its content.
2. Make a discount code, FIRST50: 100% off, at most 50 uses.
3. The link with the code in it (it ends in /FIRST50) goes into `shop.json` as `gift_url`, the product ID as
   `gumroad_product_id`. Then run `python3 site/build.py` and upload the site again.
4. Use the link yourself once and unlock the app with the key, before anybody else gets it.

- A free key works on **1 Mac**, a paid one on **3**. The app asks Gumroad.
- If a key gets passed around, switch it off in Gumroad (Sales, the customer). The app stops within about a month.
- The app itself may be passed on to anyone. Without a key it does 20 songs, so that is advertising.

### What counts as demand

Views and comments are cheap. Netlify counts these for you, without names:

| Signal | Where | Good sign (my guess) |
|---|---|---|
| Tried a song | Forms, count, "song" | 1 in 4 people you sent the link |
| Took a file to rekordbox | Forms, count, "file" | 1 in 10 |
| Wanted the app | Forms, early (or Gumroad) | 1 in 10, because it's free |
| **Paid $29** | Gumroad | 5 people |

Only the last line is demand for something that costs money. Free copies tell you whether it's useful, not whether it sells.

- **App or browser?** The form asks what people DJ with. If more than half say Windows, the thing to sell is the browser version.
- **After five sales** you've kept about $122. Then pay Apple the $99.
- **Stop or change it:** three different videos, 50 links sent, and nobody wants it even for free.

The rest of this page is for selling. These are the steps only you can do.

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
7. **Make the download.** Double-click `Release Arsis.command`. It ends with `dist/Arsis-1.7.1.dmg`.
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
> - The first drop is on pad 4, or wherever you want it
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
