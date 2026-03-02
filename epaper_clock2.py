#!/usr/bin/env python3
import time
import logging
import subprocess
import ntplib
from PIL import Image, ImageDraw, ImageFont
from waveshare_epd import epd2in9b_V4

logging.basicConfig(level=logging.INFO)

WEEKDAYS = ["月", "火", "水", "木", "金", "土", "日"]

FONT_NOTO_BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
FONT_MONO_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"

font_date = ImageFont.truetype(FONT_NOTO_BOLD, 30, index=0)
font_time = ImageFont.truetype(FONT_MONO_BOLD, 96)
font_msg = ImageFont.truetype(FONT_NOTO_BOLD, 20, index=0)

LED_PATH = "/sys/class/leds/ACT/brightness"

NTP_SERVER = "133.243.238.164"
NTP_INTERVAL_SEC = 2 * 3600
NTP_STEP = 2 * 3600
NTP_MIN_INTERVAL = 2 * 3600
NTP_TIMEOUT = 3
NTP_INITIAL_RETRY = 3

DISP_W = 296
DISP_H = 128


def led_off():
    try:
        with open(LED_PATH, "w") as f:
            f.write("0")
        with open("/sys/class/leds/ACT/trigger", "w") as f:
            f.write("none")
        logging.info("LED turned off")
    except Exception as e:
        logging.warning(f"LED control failed: {e}")


class NtpSync:
    def __init__(self):
        self.interval = NTP_INTERVAL_SEC
        self.last_sync = 0

    def _wait_for_network(self, epd):
        attempt = 0
        while True:
            attempt += 1
            show_status(epd, "起動中...",
                        f"ネットワーク待機中 ({attempt})")
            subprocess.run(
                ["wpa_cli", "-i", "wlan0", "reassociate"],
                capture_output=True,
            )
            subprocess.run(
                ["iw", "dev", "wlan0", "set", "power_save", "off"],
                capture_output=True,
            )
            ret = subprocess.run(
                ["ping", "-c", "1", "-W", "2", "192.168.11.1"],
                capture_output=True,
            )
            if ret.returncode == 0:
                logging.info(f"Network up after {attempt} attempts")
                return
            logging.warning(f"Gateway unreachable, attempt {attempt}")
            time.sleep(2)

    def initial_sync(self, epd):
        self._wait_for_network(epd)
        attempt = 0
        while True:
            attempt += 1
            show_status(epd, "起動中...",
                        f"時刻取得中 (試行{attempt}回目)")
            try:
                c = ntplib.NTPClient()
                resp = c.request(NTP_SERVER, version=3,
                                 timeout=NTP_TIMEOUT)
                subprocess.run(
                    ["sudo", "date", "-s",
                     time.strftime("%Y-%m-%d %H:%M:%S",
                                   time.gmtime(resp.tx_time))],
                    capture_output=True,
                )
                logging.info(f"NTP initial sync OK, offset: {resp.offset:.4f}s")
                self.last_sync = time.monotonic()
                return
            except Exception as e:
                logging.warning(f"NTP attempt {attempt} failed: {e}")
                time.sleep(NTP_INITIAL_RETRY)

    def maybe_sync(self):
        now = time.monotonic()
        if now - self.last_sync < self.interval:
            return
        self.last_sync = now
        try:
            c = ntplib.NTPClient()
            resp = c.request(NTP_SERVER, version=3,
                             timeout=NTP_TIMEOUT)
            offset = abs(resp.offset)
            logging.info(f"NTP offset: {resp.offset:.4f}s from {NTP_SERVER}")
            if offset > 1.0:
                subprocess.run(
                    ["sudo", "date", "-s",
                     time.strftime("%Y-%m-%d %H:%M:%S",
                                   time.gmtime(resp.tx_time))],
                    capture_output=True,
                )
                logging.info("NTP: time corrected")
                self.interval = max(NTP_MIN_INTERVAL,
                                    self.interval - NTP_STEP)
            else:
                self.interval += NTP_STEP
            logging.info(f"NTP: next sync in {self.interval // 3600}h")
        except Exception as e:
            logging.warning(f"NTP sync failed: {e}")


def show_status(epd, line1, line2):
    black = Image.new("1", (DISP_W, DISP_H), 255)
    draw = ImageDraw.Draw(black)
    draw.text((20, 35), line1, font=font_msg, fill=0)
    draw.text((20, 65), line2, font=font_msg, fill=0)
    epd.display_Fast(epd.getbuffer(black), None)


def draw_clock():
    now = time.localtime()
    black = Image.new("1", (DISP_W, DISP_H), 255)
    draw = ImageDraw.Draw(black)

    # Line 1: date
    date_str = time.strftime("%Y", now) + "年" \
             + time.strftime("%m", now) + "月" \
             + time.strftime("%d", now) + "日" \
             + "(" + WEEKDAYS[now.tm_wday] + ")"
    draw.text((4, -8), date_str, font=font_date, fill=0)

    # Separator
    draw.line([(4, 34), (DISP_W - 4, 34)], fill=0, width=1)

    # Line 2: HH:MM centered
    time_str = time.strftime("%H:%M", now)
    bbox = draw.textbbox((0, 0), time_str, font=font_time)
    tw = bbox[2] - bbox[0]
    tx = (DISP_W - tw) // 2
    draw.text((tx, 30), time_str, font=font_time, fill=0)

    return black


def sleep_until_next_minute():
    now = time.time()
    seconds_to_next = 60 - (now % 60) + 0.1
    time.sleep(seconds_to_next)


def main():
    epd = epd2in9b_V4.EPD()
    ntp = NtpSync()

    try:
        epd.init()
        epd.Clear()

        show_status(epd, "起動中...", "初期化完了")

        ntp.initial_sync(epd)
        led_off()

        # Switch to fast mode for all updates
        epd.init_Fast()

        # Initial display
        black = draw_clock()
        epd.display_Fast(epd.getbuffer(black), None)

        while True:
            sleep_until_next_minute()
            ntp.maybe_sync()
            black = draw_clock()
            epd.display_Fast(epd.getbuffer(black), None)

    except KeyboardInterrupt:
        logging.info("Interrupted")
    finally:
        epd.init()
        epd.Clear()
        epd.sleep()
        logging.info("Sleep")


if __name__ == "__main__":
    main()
