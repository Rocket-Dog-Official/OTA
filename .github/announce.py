#!/usr/bin/env python3
"""Announces new builds on Telegram and Discord. Pass --test and a codename for a test
post, or --post and a codename to post its current build again. "all" takes every device."""
import base64, colorsys, glob, html, json, math, os, random, re, subprocess, sys, textwrap, time, urllib.error, urllib.request, uuid
from datetime import datetime, timezone
from io import BytesIO

from PIL import Image, ImageChops, ImageDraw, ImageFilter

LOGO = "https://raw.githubusercontent.com/Synkaeon/.github/main/profile/Banner.svg"
# The branch that lists the builds that were posted already.
RECORD = "announced"
CHAT = "https://t.me/SynkaeonChat"
DOWNLOADS = "https://synkaeon.github.io/downloads/#"
SAMPLE = {"oem": "Test", "device": "Test device", "version": "1.0", "size": 2 << 30, "timestamp": 1798459200,
          "filename": "Synkaeon-17.0-20261228-test-1.0-Official.zip", "download": CHAT, "maintainer": "Test"}

# Size of the banner, center of the phone and its ring, and where the text starts.
W, H = 1280, 720
CX, CY, RING = 292, 360, 280
LEFT = 590
FRAMES = 120


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout


def load(text):
    return (json.loads(text).get("response") or [None])[0]


def announced(branch, path):
    """The timestamp of the last build posted for a device, kept outside of the history of this branch."""
    try:
        return int(json.loads(git("show", f"origin/{RECORD}:{branch}/{os.path.basename(path)}"))["timestamp"])
    except subprocess.CalledProcessError:
        return 0


def remember(branch, path, b):
    """Writes down that a build was posted, so that it is never posted by itself again."""
    if int(b["timestamp"]) <= announced(branch, path):
        return True
    url = f"repos/{os.environ['GITHUB_REPOSITORY']}/contents/{branch}/{os.path.basename(path)}"
    text = json.dumps({"timestamp": int(b["timestamp"]), "filename": b["filename"]}, indent=2) + "\n"
    for wait in (2, 5, 10):
        old = subprocess.run(["gh", "api", f"{url}?ref={RECORD}", "-q", ".sha"], capture_output=True, text=True)
        put = subprocess.run(["gh", "api", "-X", "PUT", url, "-f", f"branch={RECORD}", "-f", f"message={b['filename']}",
                              "-f", "content=" + base64.b64encode(text.encode()).decode(),
                              *(["-f", "sha=" + old.stdout.strip()] if old.returncode == 0 else [])],
                             capture_output=True, text=True)
        if put.returncode == 0:
            return True
        time.sleep(wait)
    print(f"::error::Posted {b['filename']}, but could not write it down: {put.stderr.strip()}")
    return False


def with_device(b, codename):
    """Adds the maintainer and device details, which both branches read from cnb."""
    try:
        device = load(git("show", f"origin/cnb:devices/{codename}.json"))
    except subprocess.CalledProcessError:
        device = None
    if not device:
        sys.exit(f"Add devices/{codename}.json to the cnb branch first")
    return {**b, **device}


def accent(phone):
    """The strongest color of the picture, bright enough to glow on the dark background."""
    small = phone.convert("RGBA").resize((48, 48))
    weights = [0.0] * 24
    for r, g, b, a in small.getdata():
        h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
        if a > 200:
            weights[int(h * 24) % 24] += s * s * v
    if max(weights) < 20:
        return "#9C92FF"
    r, g, b = colorsys.hsv_to_rgb((weights.index(max(weights)) + 0.5) / 24, 0.75, 1)
    return f"#{int(r * 255):02X}{int(g * 255):02X}{int(b * 255):02X}"


def render(body, defs=""):
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}"><defs>{defs}</defs>{body}</svg>'
    png = subprocess.run(["rsvg-convert"], input=svg.encode(), capture_output=True, check=True).stdout
    return Image.open(BytesIO(png)).convert("RGBA")


def layers(b, codename):
    """Draws what doesn't move: the glow behind the streaks, and the phone and text over them."""
    logo = urllib.request.urlopen(LOGO, timeout=30).read().decode()
    logo_defs = re.search(r"<defs>(.*?)</defs>", logo, re.S).group(1)
    paths = "".join(re.findall(r"<path .*?/>", logo, re.S))
    file = f"images/{codename}.webp"
    if not os.path.exists(file):
        subprocess.run(["git", "checkout", "-q", "origin/cnb", "--", file], stderr=subprocess.DEVNULL)
    phone = Image.open(file).convert("RGBA") if os.path.exists(file) else None
    color = accent(phone) if phone else "#9C92FF"

    glow = lambda i, c, o: (f'<radialGradient id="{i}"><stop offset="0" stop-color="{c}" stop-opacity="{o}"/>'
                            f'<stop offset="1" stop-color="{c}" stop-opacity="0"/></radialGradient>')
    back = render(f'<rect width="{W}" height="{H}" fill="#0A0A0F"/>'
                  f'<ellipse cx="{CX - 90}" cy="{CY + 150}" rx="520" ry="430" fill="url(#a)"/>'
                  f'<ellipse cx="{CX + 130}" cy="{CY - 190}" rx="560" ry="420" fill="url(#v)"/>',
                  glow("a", color, 0.42) + glow("v", "#5B4FD6", 0.6))

    names = [n.strip() for n in b["device"].split("/") if n.strip()]
    if " " not in names[0]:
        names[0] = f'{b["oem"]} {names[0]}'
    lines = [(line.rstrip(" -"), "#F4F5FA") for line in textwrap.wrap(names[0], 18)[:2]]
    lines += [(name, "#9C92FF") for name in names[1:3]]
    size = min(76, int(1050 / max(len(line) for line, _ in lines)))
    by = codename + (f'  •  Maintained by {b["maintainer"]}' if b.get("maintainer") else "")
    small = min(30, int(1150 / len(by)))
    # Centered between the logo and the labels, whether the device has one name or three.
    lines = lines[:3]
    top, bottom = 222, 566
    height = int(size * 1.12) * len(lines) + small + 6
    text, y = "", (top + bottom - height) // 2 + int(size * 0.86)
    for line, fill in lines:
        text += f'<text x="{LEFT}" y="{y}" font-size="{size}" font-weight="800" fill="{fill}">{html.escape(line)}</text>'
        y += int(size * 1.12)
    text += f'<text x="{LEFT}" y="{y - int(size * 0.86) + small + 6}" font-size="{small}" font-weight="500" fill="#C9CBD8">{html.escape(by)}</text>'
    android = (re.search(r"-(\d+)(\.\d+)?-", b["filename"]) or [0, ""])[1]
    x = LEFT
    for label, solid in ((f'Synkaeon {b["version"]}', True), (f"Android {android}", False)):
        # The slanted edges of the logo.
        width = 54 + 15.5 * len(label)
        shape = f"M{x + 14} 588H{x + width + 14}L{x + width} 640H{x}Z"
        text += (f'<path d="{shape}" fill="{"#9C92FF" if solid else "none"}" stroke="#9C92FF" stroke-width="2"/>'
                 f'<text x="{x + width / 2 + 7}" y="624" font-size="27" font-weight="700" text-anchor="middle" '
                 f'fill="{"#0A0A0F" if solid else "#C9C4FF"}">{html.escape(label)}</text>')
        x += width + 26
    front = render(f'<g transform="translate({LEFT - 6} 116) scale(0.8)">{paths}</g>'
                   f'<g font-family="Inter, Roboto, sans-serif" font-style="italic">{text}</g>', logo_defs)
    if phone:
        # Turned at twice the size, so that its edges stay smooth.
        scale = min(410 / phone.width, 480 / phone.height)
        phone = phone.resize((round(phone.width * scale * 2), round(phone.height * scale * 2)), Image.LANCZOS)
        phone = phone.rotate(5, Image.BICUBIC, expand=True)
        phone = phone.resize((phone.width // 2, phone.height // 2), Image.LANCZOS)
        at = (CX - phone.width // 2, CY - phone.height // 2)
        shadow = Image.new("RGBA", (W, H))
        shadow.paste((0, 0, 0, 170), (at[0] + 6, at[1] + 20), phone.getchannel("A"))
        front = Image.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(24)), front)
        front.alpha_composite(phone, at)
    return back.convert("RGB"), front


def frames(b, codename):
    """Streaks flying past the phone and a spark on the ring around it, in a seamless loop."""
    back, front = layers(b, codename)
    dice = random.Random(codename)
    streaks = [(dice.uniform(0, 2 * math.pi), dice.random(), dice.choice((1, 1, 2)), dice.uniform(0.5, 1),
                dice.choice(((156, 146, 255), (244, 245, 250), (91, 79, 214)))) for _ in range(230)]
    # Less light behind the text.
    calm = Image.new("L", (W, 1), 60)
    calm.putdata([max(60, min(255, 255 - (x - LEFT + 60) * 3)) for x in range(W)])
    calm = calm.resize((W, H)).convert("RGB")
    for n in range(FRAMES):
        t = n / FRAMES
        # Drawn at twice the size, so that the lines stay smooth.
        light = Image.new("RGB", (2 * W, 2 * H))
        draw = ImageDraw.Draw(light)
        for angle, start, laps, power, tint in streaks:
            p = (start + laps * t) % 1
            near, far = 150 + 900 * p ** 1.7, 150 + 900 * min(1, p + 0.05) ** 1.7
            fade = power * math.sin(math.pi * p) ** 0.7
            draw.line([(2 * (CX + math.cos(angle) * d), 2 * (CY + math.sin(angle) * d)) for d in (near, far)],
                      tuple(int(c * fade) for c in tint), 2 + round(4 * p))
        box = lambda r: tuple(2 * v for v in (CX - r, CY - r, CX + r, CY + r))
        draw.ellipse(box(RING), outline=(58, 52, 112), width=4)
        head = 360 * t - 60
        for i in range(60):
            k = (i / 59) ** 2
            draw.arc(box(RING + 1), head - 110 + i * 110 / 60, head - 110 + (i + 1.4) * 110 / 60,
                     tuple(int(c * k) for c in (190, 183, 255)), 8)
        a = math.radians(head)
        x, y = 2 * (CX + math.cos(a) * RING), 2 * (CY + math.sin(a) * RING)
        draw.ellipse((x - 14, y - 14, x + 14, y + 14), (255, 255, 255))
        light = ImageChops.multiply(light.resize((W, H), Image.BOX), calm)
        light = ImageChops.add(light, light.resize((W // 4, H // 4)).filter(ImageFilter.GaussianBlur(3)).resize((W, H)))
        frame = ImageChops.add(back, light)
        frame.paste(front, (0, 0), front)
        yield frame


def banner(b, codename):
    """Returns the banner as a video Telegram plays in a loop."""
    ffmpeg = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", "30", "-i", "-",
         "-an", "-c:v", "libx264", "-preset", "slow", "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
         "banner.mp4"], stdin=subprocess.PIPE)
    for frame in frames(b, codename):
        ffmpeg.stdin.write(frame.tobytes())
    ffmpeg.stdin.close()
    if ffmpeg.wait():
        sys.exit("Could not make the banner")
    with open("banner.mp4", "rb") as video:
        return video.read()


def send(where, url, fields, name, file, kind, content):
    """Posts the fields and one file. Returns whether it worked."""
    edge = uuid.uuid4().hex
    body = b"".join(f'--{edge}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
                    for k, v in fields.items())
    body += (f'--{edge}\r\nContent-Disposition: form-data; name="{name}"; filename="{file}"\r\n'
             f'Content-Type: {kind}\r\n\r\n').encode() + content + f"\r\n--{edge}--\r\n".encode()
    # Discord turns away the default user agent of Python.
    request = urllib.request.Request(url, body, {"Content-Type": f"multipart/form-data; boundary={edge}",
                                                 "User-Agent": "Synkaeon-OTA (https://github.com/Synkaeon/OTA, 1.0)"})
    try:
        urllib.request.urlopen(request, timeout=60).read()
    except urllib.error.HTTPError as error:
        print(f"::error::{where} refused the post: {error.read().decode(errors='replace')}")
        return False
    except OSError as error:
        # Without the address, it holds the token.
        print(f"::error::Could not reach {where}: {type(error).__name__}")
        return False
    print("Posted on", where)
    return True


def discord(b, codename, android, date, apps, rows, test):
    """The same post as an embed. Webhooks can't have buttons, so the links are in the text."""
    # Embeds don't play videos, but they do play GIFs.
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", "banner.mp4", "-vf",
                    "fps=20,scale=800:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=256[p];"
                    "[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle", "banner.gif"], check=True)
    with open("banner.gif", "rb") as gif:
        content = gif.read()
    text = lambda key: re.sub(r"([\\*_`~|\[\]<>])", r"\\\1", str(b.get(key) or ""))
    links = [button for row in rows for button in row if button["url"] != CHAT]
    embed = {
        "title": ("TEST, please ignore: " if test else "") + f'Synkaeon {b["version"]} for {b["oem"]} {b["device"]}'[:220],
        "url": rows[0][0]["url"],
        "description": " • ".join(f'[**{re.sub(r"[][]", "", button["text"])}**]({button["url"]})' for button in links),
        "color": 0x9C92FF,
        "fields": [{"name": "Android", "value": android or "-", "inline": True},
                   {"name": "Build date", "value": f"{date:%Y/%m/%d}", "inline": True},
                   {"name": "Size", "value": f'{int(b["size"]) / 2**30:.2f} GB', "inline": True},
                   {"name": "Maintainer", "value": text("maintainer") or "-", "inline": True},
                   {"name": "Codename", "value": codename, "inline": True}],
        "image": {"url": "attachment://banner.gif"},
        "footer": {"text": f"This build {apps}"},
    }
    payload = {"username": "Synkaeon", "embeds": [embed], "allowed_mentions": {"parse": []}}
    return send("Discord", os.environ["DISCORD_WEBHOOK"].strip().split("?")[0] + "?wait=true",
                {"payload_json": json.dumps(payload)}, "files[0]", "banner.gif", "image/gif", content)


def announce(path, b, branch, test):
    codename = os.path.basename(path)[:-5]
    b = with_device(b, codename)
    e = lambda key: html.escape(str(b.get(key) or ""))
    link = lambda key: b[key] if str(b.get(key) or "").startswith("http") else None
    android = (re.search(r"-(\d+)(\.\d+)?-", b["filename"]) or [0, ""])[1]
    date = datetime.fromtimestamp(int(b["timestamp"]), timezone.utc)
    apps = "does not include Google Apps" if branch.endswith("vanilla") else "includes Google Apps"
    tag = lambda s: "#" + re.sub(r"\W", "", s)
    caption = f'''{"<b>TEST, please ignore</b>" + chr(10) if test else ""}<b>#Synkaeon {e("version")} | {date:%Y/%m/%d}</b>
For {e("oem")} {e("device")}

<b>Android version:</b> {android}
<b>Synkaeon version:</b> {e("version")}
<b>Size:</b> {int(b["size"]) / 2**30:.2f} GB
<b>Filename:</b> {html.escape(b["filename"].removesuffix(".zip"))}
{f"<b>Maintained by:</b> {e('maintainer')}" + chr(10) if b.get("maintainer") else ""}
<b>Note:</b> This build {apps}

#Synkaeon #Android{android} {tag(b["oem"])} {tag(codename)}'''
    # The website only has the builds of cnb.
    page = b["download"] if branch.endswith("vanilla") else DOWNLOADS + codename
    rows = [[{"text": "Download", "url": page}]]
    if os.path.exists(f"changelogs/{codename}.txt"):
        # Link this exact version, so that old posts keep their own changelog.
        sha = git("rev-parse", "HEAD").strip()
        rows[0].append({"text": "Changelog", "url": f"https://raw.githubusercontent.com/"
                        f"{os.environ['GITHUB_REPOSITORY']}/{sha}/changelogs/{codename}.txt"})
    if link("forum"):
        rows.append([{"text": "XDA thread", "url": b["forum"]}])
    if link("paypal"):
        rows.append([{"text": f'Support {b.get("maintainer") or "the maintainer"}', "url": b["paypal"]}])
    rows.append([{"text": "Join the chat", "url": CHAT}])
    if link("chat"):
        # The group of the device, next to the one for everyone.
        rows[-1] = [{"text": f"{codename} chat", "url": b["chat"]}, {"text": "Synkaeon chat", "url": CHAT}]
    fields = {"chat_id": os.environ["TELEGRAM_CHAT"], "caption": caption, "parse_mode": "HTML",
              "reply_markup": json.dumps({"inline_keyboard": rows})}
    video = banner(b, codename)
    where = os.environ.get("WHERE") or "both"
    done = []
    if where != "discord":
        api = os.environ.get("TELEGRAM_API", "https://api.telegram.org")
        done.append(send("Telegram", f'{api}/bot{os.environ["TELEGRAM_TOKEN"]}/sendAnimation', fields,
                         "animation", "banner.mp4", "video/mp4", video))
    if where != "telegram":
        if os.environ.get("DISCORD_WEBHOOK"):
            done.append(discord(b, codename, android, date, apps, rows, test))
        else:
            print("::warning::DISCORD_WEBHOOK is not set, so nothing was posted on Discord")
    if any(done) and not test:
        done.append(remember(branch, path, b))
    return all(done)


def main():
    branch = os.environ.get("GITHUB_REF_NAME", "cnb")
    fine = True
    if sys.argv[1:2] in (["--test"], ["--post"]):
        test = sys.argv[1] == "--test"
        every = sys.argv[2] == "all"
        paths = sorted(glob.glob("builds/*.json")) if every else [f"builds/{sys.argv[2]}.json"]
        builds = [(path, load(open(path).read())) for path in paths]
        if test and not every:
            builds = [(path, b or SAMPLE) for path, b in builds]
        builds = [(path, b) for path, b in builds if b and b.get("download")]
        if not builds:
            sys.exit("No build to post")
        # Oldest first, as they came out.
        for path, b in sorted(builds, key=lambda build: int(build[1]["timestamp"])):
            fine = announce(path, b, branch, test) and fine
        return fine
    try:
        git("rev-parse", "--verify", f"origin/{RECORD}")
    except subprocess.CalledProcessError:
        # Without the record every build would look new.
        sys.exit(f"The {RECORD} branch is missing, so nothing was posted")
    # Look at every build and not at the push itself, which a force push makes unreliable.
    for path in sorted(glob.glob("builds/*.json")):
        try:
            new = load(open(path).read())
            if not new or int(new["timestamp"]) <= announced(branch, path):
                continue
            if not new.get("download"):
                print("No download link yet in", path)
                continue
            fine = announce(path, new, branch, False) and fine
        except (SystemExit, Exception) as error:
            # One broken file must not hold back the other devices.
            print(f"::error file={path}::{type(error).__name__}: {error}")
            fine = False
    return fine


sys.exit(0 if main() else 1)
