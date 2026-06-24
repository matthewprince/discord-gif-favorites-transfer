# discord-gif-favorites-transfer

Copy your favorited GIFs from one Discord account to another. All of them, in one request.

I had ~900 favorites stuck on an old account and wanted them on a new one. Turns out Discord doesn't keep favorites as individual things you can move one by one. The whole list is a single protobuf blob in your account settings (`settings-proto/2`). So instead of re-sending and re-favoriting 900 GIFs by hand, you read that blob off account A and write it onto account B. One read, one write. 900 favorites move as fast as one would.

Nothing gets downloaded or re-uploaded, it only copies the references. Nice side effect: GIFs whose URLs 404 if you open them directly still work on the new account, because Discord renders them through its own proxy the same way it always did.

## the slow way (don't)

Every "how do i move my favorites" answer online is basically: spam every GIF into a DM on the new account, favorite each one, repeat 900 times. That's hundreds of rate-limited clicks, or a flaky script babysitting a loop. This skips all of it.

## setup

- python 3.8+
- `pip install -r requirements.txt` (one dep, blackboxprotobuf)

## you need both tokens

One for the account you're copying from, one for the account you're copying to.

Grabbing a token:
1. open Discord in a browser, not the desktop app
2. F12, go to the Network tab
3. click around so requests show up (open a DM or a server)
4. click any `/api/v9/` request, look at Request Headers, copy the `authorization` value

That's it. Do it once per account.

Your token is full access to your account, so don't paste it into anything sketchy, and change your password when you're done to kill it.

## running it

Dry run by default. Reads both accounts, backs up the destination's settings to a file, prints the counts, writes nothing:

```
python transfer_gifs.py
```

It'll ask for both tokens (input is hidden). If the numbers look right, send it for real:

```
python transfer_gifs.py --write
```

Don't want to type tokens at a prompt, pass them as flags or env vars:

```
python transfer_gifs.py --source-token SRC --dest-token DST --write
DISCORD_SOURCE_TOKEN=SRC DISCORD_DEST_TOKEN=DST python transfer_gifs.py --write
```

flags:
- `--write` actually applies it. without it you get a dry run.
- `--replace` overwrites the destination's existing favorites instead of merging. default is merge.
- `--source-token` / `--dest-token` pass tokens on the command line
- `--backup PATH` where to dump the destination's old settings. default `dest_settings_backup.json`

When it finishes, open the GIF picker on the new account. If they're not showing yet, restart the client (ctrl+r) so it resyncs.

## how it works

Favorites are the `favorite_gifs` field inside the FrecencyUserSettings protobuf at `settings-proto/2`, a map of url to `{format, src, width, height, order}`. The tool:

1. GETs that blob off the source, decodes it, finds the favorites field by structure
2. GETs and backs up the destination blob, splices the favorites in (merging by default)
3. re-encodes and checks the round trip still decodes to the same count
4. PATCHes it onto the destination, then re-reads from the server to confirm

I used blackboxprotobuf so you don't have to keep a copy of Discord's actual `.proto` around and watch it rot every time they change something.

## careful

- dry run is the default, nothing happens until you add `--write`
- it backs up the destination's settings first, so if it goes sideways you can PATCH `dest_settings_backup.json` back
- it only writes the favorites field, the rest of your settings are left alone

## the obligatory warning

This talks to Discord with your user token, which is automating a user account and against their TOS. It's for moving your own GIFs between your own accounts. If your account catches a ban that's on you, not me. There are a hundred token tools on GitHub already, this is one more.

## license

MIT, do whatever.
