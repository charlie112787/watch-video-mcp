# watch-video-mcp

讓 Gemini 看懂 Instagram 和 Threads 貼文的 MCP 伺服器，影片、圖片、純文字都可以，自己架、自己用。

> *A self-hosted MCP server that lets the Gemini app see Instagram and Threads posts: videos (as a time-stamped photo wall plus transcript), pictures, carousels and text-only posts, together with the post text and some comments. The guide below is in Traditional Chinese.*

在 Gemini 貼上連結，它會拿到：

- **圖片**：單張直接給；輪播貼文拼成一張總覽，每張標上編號
- **影片照片牆**：整支影片平均取 24 格（12 秒以內取 12 格），拼成一張圖，每格標上時間
- **影片逐字稿**：附時間，使用 Cloudflare Workers AI 的 Whisper（選用）
- **貼文資訊**：內文、讚數、留言數、發文時間；Threads 還包含作者自己接的串文、引用的貼文、附加連結，以及回覆上方的原文
- **部分留言**：平台給未登入訪客看的那幾則，IG 約 12 則，Threads 約 20 到 30 則

實測一支 2 分 50 秒的 Reel，同一個問題各問一次：用這個工具 48 秒答完，並講出完整故事；只貼連結讓 Gemini 自己開瀏覽器看，花了 103 秒，而且沒看到後半段。

## 運作方式

```
Gemini ──https──> Cloudflare Tunnel ──> watch-video（你的電腦或伺服器）
                                          ├─ 讀取公開貼文頁面、下載圖片和影片
                                          ├─ ffmpeg 擷取畫面，拼成照片牆
                                          └─ Cloudflare Workers AI 轉逐字稿（選用）
```

Gemini 從 Google 的伺服器連過來，所以你的 MCP 一定要有公開的 https 網址。Cloudflare Tunnel 可以做到這點，不用開路由器的 port，也不用固定 IP。

## 需要準備

- 一台能跑 Docker 的電腦或伺服器（要含 Docker Compose），使用時必須開著
- 個人 Google 帳號，並且能在 Gemini 新增自訂連接器（見下方說明）
- 想要固定網址：Cloudflare 帳號，以及一個已加到 Cloudflare 的網域
- 想要逐字稿：Cloudflare 帳號

> [!NOTE]
> [Google 的說明](https://support.google.com/gemini/answer/17209137?hl=en)寫著自訂連接器目前只開放給美國、年滿 18 歲的個人帳號，且只支援英文，也要開啟歷史記錄。作者用繁體中文介面的 Pro 帳號可以正常使用，但不保證每個帳號都有。建議先到 Gemini 確認看得到「+ 自訂」，再開始架設。

## 1. 先用臨時網址試試看

不用 Cloudflare 帳號，也不用網域：

```bash
git clone https://github.com/charlie112787/watch-video-mcp.git
cd watch-video-mcp
cp .env.example .env
docker compose --profile quick up -d --build
```

查臨時網址：

```bash
docker compose logs cloudflared-quick
```

在輸出裡找 `https://xxxx.trycloudflare.com`。

查密碼路徑（第一次啟動時自動產生）：

```bash
docker compose exec watch-video cat /data/secret_path.txt
```

兩段用 `/` 接起來，就是要給 Gemini 的完整網址：

```
https://xxxx.trycloudflare.com/密碼路徑
```

臨時網址每次重啟都會變，只適合試用。試完要停掉：

```bash
docker compose --profile quick down
```

## 2. 換成固定網址（Cloudflare Tunnel）

### 建立 Tunnel

1. 到 [Cloudflare 的 Tunnels 頁面](https://dash.cloudflare.com/?to=/:account/tunnels)（Networking > Tunnels），按 **Create Tunnel**，取個名字。
2. 畫面會顯示安裝指令。**不用執行**，只要複製裡面 `eyJ` 開頭的那一長串 token。
3. 打開 `.env`，填入：

   ```
   TUNNEL_TOKEN=eyJ...
   ```

4. 啟動：

   ```bash
   docker compose --profile tunnel up -d --build
   ```

   Tunnel 的狀態變成 **Healthy** 就是連上了。

### 指定網址

1. 進入剛才的 Tunnel，在 **Routes** 按 **Add route**，選 **Published application**。
2. **Hostname** 填你要的子網域，例如 `watch-video`，再選你的網域。
3. **Service URL** 填：

   ```
   http://watch-video:8000
   ```

4. 按 **Add route**。

用瀏覽器打開 `https://watch-video.你的網域/healthz`，看到 `ok` 就成功了。

> [!IMPORTANT]
> 不要在這個網址前面加 Cloudflare Access 之類的登入頁，Gemini 會連不進來。

<details>
<summary>已經有自己的 cloudflared？</summary>

不需要再開一個。只啟動主程式：

```bash
docker compose up -d --build
```

然後在你原有的 Tunnel 新增 route。Service URL 看 cloudflared 跑在哪裡：

| cloudflared 的位置 | Service URL | 要改的設定 |
|---|---|---|
| 同一台機器，直接安裝 | `http://localhost:8096` | 無 |
| 其他容器或其他機器 | `http://這台機器的區網 IP:8096` | `.env` 設 `BIND_ADDR=0.0.0.0` |

</details>

## 3. 開啟逐字稿（選用）

沒設定也能用，只是 Gemini 不知道影片裡說了什麼。

1. 到 [Cloudflare 的 Workers AI 頁面](https://dash.cloudflare.com/?to=/:account/ai/workers-ai)，按 **Use REST API**。
2. 按 **Create a Workers AI API Token** 建立並複製 token，同一頁也會顯示 **Account ID**。
3. 填進 `.env`：

   ```
   CF_ACCOUNT_ID=你的 Account ID
   CF_API_TOKEN=你的 token
   ```

4. 重新執行一次啟動指令就會套用：

   ```bash
   docker compose --profile tunnel up -d
   ```

免費額度每天約可轉 200 分鐘的聲音，台灣時間早上 8 點重置。免費方案用完只會沒有逐字稿，照片牆照常。最新的額度請看[官方價格頁](https://developers.cloudflare.com/workers-ai/platform/pricing/)。

## 4. 檢查伺服器

加到 Gemini 之前，先確認整條路是通的。電腦上要有 Python，不用另外裝套件：

```bash
python check.py https://watch-video.你的網域/密碼路徑
```

看到 `OK, tools: watch_video, zoom_video` 就可以了。後面再加一條貼文連結，會真的跑一次，並把 Gemini 會收到的圖片存在目前的資料夾：

```bash
python check.py https://watch-video.你的網域/密碼路徑 https://www.instagram.com/reel/XXXX/
```

## 5. 在 Gemini 設定

要用電腦的瀏覽器設定。Google 表示連結後手機 App 也能用，但作者還沒測過。

1. 打開 [Gemini 的連接器頁面](https://gemini.google.com/customize/connectors)（左側選單的「自訂」→「連接器」）。
2. 按右上角的「**+ 自訂**」。
3. 在「MCP 伺服器網址」貼上完整網址，**包含密碼路徑**，按「繼續」。用戶端 ID 和密鑰不用填。
4. 看過說明後勾選同意，按「連結」。
5. 名稱會自動帶出 **Watch Video**，下面列出 `watch_video` 和 `zoom_video`。再按一次「連結」。

連接器跟著 Google 帳號走，換帳號要重新加一次。

## 6. 使用

1. 開新對話，把輸入框下方的「對話」切換成「**任務**」。
2. 輸入 `@Watch`，從選單**點選 Watch Video**。
3. 貼上連結和問題，送出：

   ```
   @Watch Video https://www.instagram.com/reel/XXXX/ 這支影片在講什麼？留言區有什麼反應？
   ```

要注意：

- **模型會影響看不看得到圖片**：實測同一支影片，Helium 看得到，Neon 說圖片是空白的。看不到時先換成 Helium。
- **任務模式比較穩**：完整測試是在任務模式做的。對話模式有人用過也看得到圖片，但沒有完整測過。
- **沒點選 `@Watch Video`**：Gemini 會自己開瀏覽器去看，比較慢。

想看清楚某一段，直接說「放大看 0:15 到 0:20」，Gemini 會改用 `zoom_video` 拿 4 張大圖。圖片也一樣，可以說「放大第 3 張」。

### 支援的連結

| 平台 | 格式 |
|---|---|
| Instagram | `/reel/…`、`/reels/…`、`/p/…`、`/tv/…`、`/share/…` |
| Threads | `/@帳號/post/…`、`/share/…`、`/t/…`（`threads.com` 和 `threads.net` 都可以） |

輪播裡同時有圖片和影片時，會先看完第一支影片，其他影片只顯示封面，可以再說「看第 3 個」。編號就是滑動的順序。

## 限制

- 只能看不登入就看得到的公開貼文。私人帳號、限時動態、有年齡或觀看對象限制的貼文都不行。
- 影片最長 15 分鐘、最大 200 MB。
- 一篇貼文最多看 20 張圖片或影片，超過的部分不會讀取。
- 照片牆是抽格畫面，兩格之間的動作、音樂和語氣不會傳給 Gemini。
- 一個對話大約能看 3 支影片。圖片很占 Gemini 的額度，看多了請開新對話。
- 留言由平台挑選，只是一部分，不一定是最熱門的。
- Instagram 或 Threads 改版時可能會失效。

## 安全與隱私

- **完整網址等於密碼。** 拿到的人就能用你的伺服器和 Workers AI 額度，不要貼到公開的地方。
- 網址外流時，刪掉密碼檔再重啟，會產生新的，之後要到 Gemini 重新連結：

  ```bash
  docker compose exec watch-video rm /data/secret_path.txt
  docker compose restart watch-video
  ```

- `.env` 裡有 token，已經列入 `.gitignore`，不要上傳。
- 程式只會連到 Instagram、Threads 和它們的圖片、影片主機，以及 Cloudflare。開啟逐字稿時，影片的聲音會送到 Cloudflare 處理。
- 貼文、圖片、影片和逐字稿暫存在 Docker volume。超過 3 天的，會在下次讀取新貼文時清掉。
- 留言是陌生人寫的，可能藏有想操控 AI 的文字。工具會提醒 Gemini 只把它當內容看，但無法保證完全擋住。

## 常見問題

| 狀況 | 處理方式 |
|---|---|
| Gemini 說看不到圖片 | 模型換成 Helium，開新對話再試；還是不行就切到**任務**模式 |
| Gemini 自己開了瀏覽器 | `@Watch Video` 要從選單點選，不能只打字 |
| 連接器連不上 | 先跑 `check.py`。出現 404 代表密碼路徑錯了或漏掉 |
| `/healthz` 出現 502 | Service URL 要填 `http://watch-video:8000`，再看 `docker compose ps` 是否都正常 |
| Tunnel 一直不是 Healthy | 看 `docker compose logs cloudflared`。網路擋 UDP 時，把 `docker-compose.yml` 裡的指令改成 `tunnel --no-autoupdate --protocol http2 run` |
| 沒有逐字稿 | 看 `docker compose logs watch-video`，多半是 token 沒填對，或當天免費額度用完 |
| 貼文讀不到 | 用無痕視窗打開連結。不登入就看不到的，工具也看不到 |

## 更新

```bash
git pull
docker compose --profile tunnel up -d --build
```

更新後如果 Gemini 還是用舊的工具說明，到連接器頁面把 Watch Video 移除再加一次。

## 給開發者

2026 年 12 月在 Gemini 網頁版實測，想自己做「回傳圖片」的 MCP 可以參考：

- 任務模式只看得到用 `EmbeddedResource` 搭配 `BlobResourceContents` 回傳的圖片。標準的 `ImageContent`、圖片網址和 resource link 都不會顯示。
- 影片和聲音檔用同樣方式傳，模型只會收到 base64 文字，無法理解。
- 圖片的 base64 大約每 1 byte 用掉 1 token，所以照片牆壓在 280 KB 以內。
- 伺服器使用 Streamable HTTP（stateless、JSON 回應），不需要 OAuth。

這些都是觀察結果，不是官方規格，之後可能會變。

環境變數：

| 名稱 | 預設 | 用途 |
|---|---|---|
| `TUNNEL_TOKEN` | 空 | Cloudflare Tunnel 的 token |
| `CF_ACCOUNT_ID`、`CF_API_TOKEN` | 空 | Workers AI，用來轉逐字稿 |
| `BIND_ADDR` | `127.0.0.1` | 主機上開放的位址 |
| `HOST_PORT` | `8096` | 主機上的 port |
| `TZ` | `Asia/Taipei` | 記錄檔的時區 |

不用 Docker 也可以，需要 Python 3.12 和 ffmpeg：

```bash
pip install -r requirements.txt
python main.py
```

這樣會監聽 `0.0.0.0:8000`，資料存在 `data/`。

## 聲明

這是個人專案，與 Meta、Google、Cloudflare 無關。請只用在你有權觀看的公開內容，遵守各平台的使用條款和著作權，不要大量抓取。

## 授權

[MIT](LICENSE)
