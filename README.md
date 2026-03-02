# e-Paper Clock 2

Raspberry Pi + WeAct Studio 2.9inch e-Paper Module で動作する時計アプリケーションです。

## 表示内容

- **1行目**: 年月日（曜日） — `2026年03月02日(月)`
- **2行目**: 24時間制の時刻 — `19:30`

毎分、高速フル更新（Fast モード）で表示を更新します。

## 起動シーケンス

1. サービス即起動 → 画面クリア →「起動中...」表示
2. Wi-Fi 接続待ち（`wpa_cli reassociate` で能動的に接続）
3. NTP 時刻同期（NICT サーバー IP 直指定で高速化）
4. 時計表示開始

※ Raspberry Pi Zero W では起動から時計表示まで約3〜5分かかります。

## ハードウェア

| 部品 | 型番 |
|---|---|
| ボード | Raspberry Pi Zero W (armv6l) |
| ディスプレイ | WeAct Studio 2.9inch e-Paper Module (黒白赤 / epd2in9b_V4 ドライバ) |
| 解像度 | 296 × 128 ピクセル |
| 接続 | SPI (GPIO) |

赤レイヤーは使用せず、黒白のみの Fast モードで動作します。

### 結線（Raspberry Pi GPIO ↔ e-Paper Module）

| e-Paper | 機能 | RPi ピン | GPIO |
|---|---|---|---|
| VCC | 電源 3.3V | 1 | 3.3V |
| GND | グランド | 6 | GND |
| DIN | SPI MOSI | 19 | GPIO10 |
| CLK | SPI SCLK | 23 | GPIO11 |
| CS | SPI CE0 | 24 | GPIO8 |
| DC | データ/コマンド | 22 | GPIO25 |
| RST | リセット | 11 | GPIO17 |
| BUSY | ビジー | 18 | GPIO24 |

## セットアップ

### 1. SPI を有効化

```bash
sudo raspi-config nonint do_spi 0
```

### 2. 依存パッケージをインストール

```bash
sudo apt-get update
sudo apt-get install -y python3-pil python3-numpy python3-spidev fonts-noto-cjk
sudo pip3 install --break-system-packages RPi.GPIO ntplib

git clone https://github.com/waveshare/e-Paper.git /tmp/e-Paper
cd /tmp/e-Paper/RaspberryPi_JetsonNano/python
sudo pip3 install --break-system-packages .
```

### 3. 動作確認

```bash
sudo python3 epaper_clock2.py
```

`Ctrl+C` で停止するとディスプレイがクリアされスリープに入ります。

### 4. 自動起動（systemd）

```bash
sudo cp epaper-clock2.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now epaper-clock2
```

## サービス管理

```bash
sudo systemctl start epaper-clock2    # 開始
sudo systemctl stop epaper-clock2     # 停止
sudo systemctl restart epaper-clock2  # 再起動
sudo journalctl -u epaper-clock2 -f   # ログ確認
```

## NTP 時刻同期

NICT 公開NTPサーバー（`133.243.238.164` / ntp.nict.jp）から適応的に時刻同期します。

- 初回は起動時にネットワーク接続後すぐ同期
- 以降 2 時間間隔で開始
- 誤差 ≤ 1秒: 次回同期までの間隔を +2 時間（徐々に伸ばす）
- 誤差 > 1秒: 時刻を補正し、間隔を −2 時間（最短 2 時間）

## フォント

| 用途 | フォント |
|---|---|
| 日付（漢字含む） | Noto Sans CJK JP Bold (30pt) |
| 時刻 | DejaVu Sans Mono Bold (96pt) |

## ライセンス

MIT
